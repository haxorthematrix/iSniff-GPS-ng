from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from database import get_session
from models import AP

router = APIRouter(prefix="/networks", tags=["networks"])
templates = Jinja2Templates(directory="templates")


@router.get("/", name="network_list")
def network_list(request: Request, session: Session = Depends(get_session)):
    networks = session.exec(select(AP).order_by(AP.last_probed.desc())).all()
    return templates.TemplateResponse(request, "network_list.html", {"networks": networks})


@router.get("/{identifier}", name="network_detail")
def network_detail(
    identifier: str, request: Request, session: Session = Depends(get_session)
):
    ap = session.exec(
        select(AP).where((AP.bssid == identifier) | (AP.ssid == identifier))
    ).first()
    return templates.TemplateResponse(request, "network_detail.html", {"ap": ap})
