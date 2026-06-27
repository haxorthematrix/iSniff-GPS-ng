from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from database import get_session
from models import Client

router = APIRouter(prefix="/clients", tags=["clients"])
templates = Jinja2Templates(directory="templates")


@router.get("/", name="client_list")
def client_list(request: Request, session: Session = Depends(get_session)):
    clients = session.exec(select(Client).order_by(Client.last_seen.desc())).all()
    return templates.TemplateResponse(request, "client_list.html", {"clients": clients})


@router.get("/{mac}", name="client_detail")
def client_detail(mac: str, request: Request, session: Session = Depends(get_session)):
    client = session.exec(select(Client).where(Client.mac == mac)).first()
    return templates.TemplateResponse(request, "client_detail.html", {"client": client})
