# Ported from original wloc.py by François-Xavier Aguessy and Côme Demoustier
# Python 3 port: str → bytes literals, chr() → bytes([n]), unicode removed
import requests
import urllib3

# Apple's location service uses a cert that doesn't match the hostname
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from proto import BSSIDApple_pb2, GSM_pb2

_APPLE_WLOC_URL = "https://gs-loc.apple.com/clls/wloc"
_HEADERS = {
    "Content-Type": "application/x-www-form-urlencoded",
    "Accept": "*/*",
    "Accept-Charset": "utf-8",
    "Accept-Encoding": "gzip, deflate",
    "Accept-Language": "en-us",
    "User-Agent": "locationd/1753.17 CFNetwork/711.1.12 Darwin/14.0.0",
}

# Fixed header prefix for Apple's binary protocol
_PROTO_PREFIX = (
    b"\x00\x01\x00\x05" + b"en_US"
    + b"\x00\x13" + b"com.apple.locationd"
    + b"\x00\x0a" + b"8.1.12B411"
    + b"\x00\x00\x00\x01\x00\x00\x00"
)


def _pad_bssid(bssid: str) -> str:
    return ":".join(e.zfill(2) for e in bssid.split(":"))


def _build_request(payload: bytes) -> bytes:
    return _PROTO_PREFIX + bytes([len(payload)]) + payload


def _parse_wifi_response(wifi_list) -> dict:
    apdict = {}
    for wifi in wifi_list.wifi:
        if wifi.HasField("location"):
            lat = wifi.location.latitude * 10 ** -8
            lon = wifi.location.longitude * 10 ** -8
            mac = _pad_bssid(wifi.bssid)
            apdict[mac] = (lat, lon)
    return apdict


def _parse_cell_response(cell_list) -> tuple[dict, dict]:
    operators = {1: "Telstra", 2: "Optus", 3: "Vodafone", 6: "Three"}
    celldict = {}
    celldesc = {}
    for cell in cell_list.cell:
        if cell.HasField("location") and cell.CID != -1:
            lat = cell.location.latitude * 10 ** -8
            lon = cell.location.longitude * 10 ** -8
            cellid = f"{cell.MCC}:{cell.MNC}:{cell.LAC}:{cell.CID}"
            try:
                name = f"{operators[cell.MNC]} LAC:{cell.LAC} CID:{cell.CID}"
            except KeyError:
                name = f"MNC:{cell.MNC} LAC:{cell.LAC} CID:{cell.CID}"
            try:
                if cell.HasField("channel"):
                    name += f" Channel:{cell.channel}"
            except ValueError:
                pass
            celldict[cellid] = (lat, lon)
            celldesc[cellid] = name
    return celldict, celldesc


def query_bssid(query, more_results: bool = True) -> dict:
    if isinstance(query, str):
        bssid_list = [query]
    elif isinstance(query, list):
        bssid_list = query
    else:
        raise TypeError("Provide 1 BSSID as str or a list of BSSIDs")

    liste_wifi = BSSIDApple_pb2.BlockBSSIDApple()
    for bssid in bssid_list:
        wifi = liste_wifi.wifi.add()
        wifi.bssid = bssid
    liste_wifi.valeur_inconnue1 = 0
    liste_wifi.valeur_inconnue2 = 0 if more_results else 1

    payload = liste_wifi.SerializeToString()
    r = requests.post(_APPLE_WLOC_URL, headers=_HEADERS, data=_build_request(payload), verify=False)

    response = BSSIDApple_pb2.BlockBSSIDApple()
    response.ParseFromString(r.content[10:])
    return _parse_wifi_response(response)


def query_cell(cell_id: str, lte: bool = False) -> tuple[dict, dict]:
    mcc, mnc, lac, cid = map(int, cell_id.split(":"))
    if lte:
        req = GSM_pb2.CellReqToApple25()
        req.cell.MCC = mcc
        req.cell.MNC = mnc
        req.cell.LAC = lac
        req.cell.CID = cid
    else:
        req = GSM_pb2.CellReqToApple1()
        cell = req.cell.add()
        cell.MCC = mcc
        cell.MNC = mnc
        cell.LAC = lac
        cell.CID = cid
        req.param3 = 0
        req.param4 = 1
        req.ua = "com.apple.Maps"

    payload = req.SerializeToString()
    r = requests.post(_APPLE_WLOC_URL, headers=_HEADERS, data=_build_request(payload), verify=False)

    response = GSM_pb2.CellInfoFromApple22() if lte else GSM_pb2.CellInfoFromApple1()
    response.ParseFromString(r.content[1:])
    return _parse_cell_response(response)
