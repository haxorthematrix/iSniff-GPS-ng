import json
from urllib.parse import unquote
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from database import get_session
from models import AP, PointDB
from services import wloc, wigle_api
from config import settings

try:
    from netaddr import EUI
    def _manuf(mac: str) -> str:
        try:
            return EUI(mac).oui.records[0]["org"].split(" ")[0].replace(",", "")
        except Exception:
            return ""
except ImportError:
    def _manuf(mac: str) -> str:
        return ""

router = APIRouter(prefix="/geolocation", tags=["geolocation"])
templates = Jinja2Templates(directory="templates")


@router.get("/apple-wifi", name="apple_wifi")
def apple_wifi(request: Request):
    return templates.TemplateResponse(request, "apple_wifi.html", {})


@router.get("/apple-wifi/{bssid}", name="apple_wifi_lookup")
def apple_wifi_lookup(
    bssid: str, request: Request, session: Session = Depends(get_session)
):
    bssid = bssid.lower()
    results = wloc.query_bssid(bssid)

    markers = [
        {"bssid": mac, "lat": lat, "lon": lon, "manuf": _manuf(mac)}
        for mac, (lat, lon) in results.items()
    ]
    map_json = json.dumps({"queried": bssid, "markers": markers})

    return templates.TemplateResponse(
        request,
        "apple_wifi.html",
        {
            "bssid": bssid,
            "results": results,
            "map_json": map_json,
            "maps_key": settings.google_maps_api_key,
        },
    )


@router.get("/apple-cell/{cell_id}", name="apple_cell")
def apple_cell(cell_id: str, request: Request):
    celldict, celldesc = wloc.query_cell(cell_id, lte=False)
    cells = [
        {"cell_id": cid, "lat": lat, "lon": lon, "desc": celldesc.get(cid, "")}
        for cid, (lat, lon) in celldict.items()
    ]
    return templates.TemplateResponse(
        request,
        "apple_cell.html",
        {
            "cell_id": cell_id,
            "lte": False,
            "results": {"cells": cells},
            "map_json": json.dumps(cells),
            "maps_key": settings.google_maps_api_key,
        },
    )


@router.get("/apple-cell-lte/{cell_id}", name="apple_cell_lte")
def apple_cell_lte(cell_id: str, request: Request):
    celldict, celldesc = wloc.query_cell(cell_id, lte=True)
    cells = [
        {"cell_id": cid, "lat": lat, "lon": lon, "desc": celldesc.get(cid, "")}
        for cid, (lat, lon) in celldict.items()
    ]
    return templates.TemplateResponse(
        request,
        "apple_cell.html",
        {
            "cell_id": cell_id,
            "lte": True,
            "results": {"cells": cells},
            "map_json": json.dumps(cells),
            "maps_key": settings.google_maps_api_key,
        },
    )


@router.get("/wigle", name="wigle_search")
def wigle_search(request: Request, ssid: str = ""):
    results = {}
    map_json = "[]"
    if ssid:
        results = wigle_api.search_ssid(ssid)
        entries = [
            {"label": key, "lat": lat, "lon": lon}
            for key, (lat, lon) in results.items()
        ]
        map_json = json.dumps(entries)
    return templates.TemplateResponse(
        request,
        "wigle.html",
        {
            "ssid": ssid,
            "results": results,
            "map_json": map_json,
            "maps_key": settings.google_maps_api_key,
        },
    )


@router.get("/wigle/{ssid}", name="wigle_lookup")
def wigle_lookup(ssid: str, request: Request):
    ssid = unquote(ssid)
    results = wigle_api.search_ssid(ssid)
    entries = [
        {"label": key, "lat": lat, "lon": lon}
        for key, (lat, lon) in results.items()
    ]
    return templates.TemplateResponse(
        request,
        "wigle.html",
        {
            "ssid": ssid,
            "results": results,
            "map_json": json.dumps(entries),
            "maps_key": settings.google_maps_api_key,
        },
    )


@router.post("/update", name="update_location")
async def update_location(request: Request, session: Session = Depends(get_session)):
    data = await request.json()
    bssid = data.get("bssid", "").lower()
    lat = data.get("lat")
    lon = data.get("lon")
    ap = session.exec(select(AP).where(AP.bssid == bssid)).first()
    if ap and lat is not None and lon is not None:
        ap.lat = lat
        ap.lon = lon
        session.add(ap)
        session.commit()
        return JSONResponse({"status": "ok"})
    return JSONResponse({"status": "error", "detail": "AP not found"}, status_code=404)


@router.post("/db/save/{name}", name="save_db")
async def save_db(name: str, request: Request, session: Session = Depends(get_session)):
    data = await request.json()
    existing = session.exec(select(PointDB).where(PointDB.name == name)).first()
    if existing:
        existing.data = json.dumps(data)
        session.add(existing)
    else:
        session.add(PointDB(name=name, data=json.dumps(data)))
    session.commit()
    return JSONResponse({"status": "ok"})


@router.get("/db/load/{name}", name="load_db")
def load_db(name: str, session: Session = Depends(get_session)):
    entry = session.exec(select(PointDB).where(PointDB.name == name)).first()
    if entry:
        return JSONResponse(json.loads(entry.data))
    return JSONResponse({"status": "error", "detail": "Not found"}, status_code=404)
