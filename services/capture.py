# Ported from iSniff_import.py — Python 3, SQLModel instead of Django ORM
import binascii
import argparse
import sys
from collections import defaultdict
from datetime import datetime, timezone

from netaddr import EUI
from scapy.all import (
    sniff, ARP, Dot11, Dot11Elt, Dot11ProbeReq,
    Dot11AssoReq, Dot11AssoResp, Dot11ReassoReq, Dot11ReassoResp, UDP,
)
from dnslib import DNSRecord
from sqlmodel import Session, select

from color import great_success, warning
from database import engine
from models import Client, AP

count = 0
client_cache: dict = defaultdict(list)


def ascii_printable(s: str) -> str:
    return "".join(c for c in s if 31 < ord(c) < 128)


def get_manuf(mac_str: str) -> str:
    try:
        mac = EUI(mac_str)
        return ascii_printable(mac.oui.records[0]["org"].split(" ")[0].replace(",", ""))
    except Exception:
        return "unknown"


def _now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def create_or_update_client(session: Session, mac: str, utc: datetime, name: str | None = None) -> Client:
    c = session.exec(select(Client).where(Client.mac == mac)).first()
    if c:
        if c.last_seen is None or c.last_seen < utc:
            c.last_seen = utc
    else:
        c = Client(mac=mac, last_seen=utc, manufacturer=get_manuf(mac))
    if name:
        c.name = name
        print(f"Updated name of {c.mac} to {name}")
    session.add(c)
    session.commit()
    session.refresh(c)
    return c


def update_db(session: Session, client_mac: str, time: float, ssid: str = "", bssid: str = "") -> None:
    utc = datetime.utcfromtimestamp(time)
    if ssid:
        a = session.exec(select(AP).where(AP.ssid == ssid)).first()
        if not a:
            a = AP(ssid=ssid, last_probed=utc, manufacturer="Unknown")
    elif bssid:
        a = session.exec(select(AP).where(AP.bssid == bssid)).first()
        if not a:
            a = AP(bssid=bssid, last_probed=utc, manufacturer=get_manuf(bssid))
    else:
        return

    if a.last_probed is None or a.last_probed < utc:
        a.last_probed = utc

    session.add(a)
    session.commit()
    session.refresh(a)

    c = create_or_update_client(session, client_mac, utc)
    if c not in a.probing_clients:
        a.probing_clients.append(c)
    session.add(a)
    session.commit()


def process(p) -> str | None:
    global count
    count += 1
    if count % 10000 == 0:
        print(count)

    with Session(engine) as session:
        if p.haslayer(ARP):
            arp = p.getlayer(ARP)
            dot11 = p.getlayer(Dot11)
            try:
                target_bssid = dot11.addr1
                source_mac = dot11.addr2
                target_mac = dot11.addr3
                if (dot11.FCfield == 1 and target_bssid != "ff:ff:ff:ff:ff:ff"
                        and arp.op == 1 and target_mac != "ff:ff:ff:ff:ff:ff"
                        and source_mac != target_mac):
                    print(
                        f"{get_manuf(source_mac)} [{source_mac}] ARP who has {arp.pdst}? "
                        f"tell {arp.psrc} -> {get_manuf(target_mac)} [{target_mac}] on BSSID {target_bssid}"
                    )
                    update_db(session, client_mac=source_mac, time=p.time, bssid=target_mac)
            except Exception:
                try:
                    from scapy.all import Ether
                    if p.haslayer(Ether):
                        source_mac = p.getlayer(Ether).src
                        target_mac = p.getlayer(Ether).dst
                        if target_mac != "ff:ff:ff:ff:ff:ff" and arp.op == 1:
                            print(
                                f"{get_manuf(source_mac)} [{source_mac}] ARP who has {arp.pdst}? "
                                f"tell {arp.psrc} -> {get_manuf(target_mac)} [{target_mac}] (Ether)"
                            )
                            update_db(session, client_mac=source_mac, time=p.time, bssid=target_mac)
                except IndexError:
                    pass

        elif p.haslayer(Dot11ProbeReq):
            mac = p.getlayer(Dot11).addr2
            for layer in p:
                if layer.haslayer(Dot11Elt) and layer.info:
                    try:
                        probed_ssid = layer.info.decode("utf-8")
                    except UnicodeDecodeError:
                        probed_ssid = f"HEX:{binascii.hexlify(layer.info).decode()}"
                        print(f"{get_manuf(mac)} [{mac}] probed for non-UTF8 SSID ({len(layer.info)} bytes, converted to \"{probed_ssid}\")")
                    if len(probed_ssid) > 0 and probed_ssid not in client_cache[mac]:
                        client_cache[mac].append(probed_ssid)
                        update_db(session, client_mac=mac, time=p.time, ssid=probed_ssid)
                        return f"{get_manuf(mac)} [{mac}] probe for {ascii_printable(probed_ssid)}"

        if p.haslayer(Dot11) and p.haslayer(UDP) and p.dst == "224.0.0.251":
            for layer in p:
                if layer.dport == 5353:
                    try:
                        d = DNSRecord.parse(layer["Raw"].load)
                        for q in d.questions:
                            if q.qtype == 255 and "_tcp.local" not in str(q.qname):
                                try:
                                    src = p.getlayer("Dot11").addr3
                                    name = str(q.qname).strip(".local")
                                    print(f"{src} is {name}")
                                    if src != "01:00:5e:00:00:fb":
                                        create_or_update_client(
                                            session, src,
                                            datetime.utcfromtimestamp(p.time),
                                            name,
                                        )
                                except AttributeError:
                                    print(warning("Error parsing MDNS"))
                    except IndexError:
                        pass
    return None


def main():
    parser = argparse.ArgumentParser(description="iSniff GPS Capture")
    parser.add_argument("-r", dest="pcap", help="pcap file to read")
    parser.add_argument("-i", dest="interface", default="mon0", help="interface to sniff (default mon0)")
    args = parser.parse_args()

    if args.pcap:
        print(f"Reading {args.pcap}...")
        sniff(offline=args.pcap, prn=process, store=0)
    else:
        print(f"Sniffing {args.interface}...")
        sniff(iface=args.interface, prn=process, store=0)

    print()
    print("Summary")
    print("-------")
    print()
    for mac, ssids in client_cache.items():
        print(f"{get_manuf(mac)} [{mac}] probed for {', '.join(map(ascii_printable, ssids))}")


if __name__ == "__main__":
    main()
