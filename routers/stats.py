from collections import Counter
from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select
from database import get_session
from models import Client, AP

router = APIRouter(prefix="/stats", tags=["stats"])
templates = Jinja2Templates(directory="templates")


@router.get("/", name="stats")
def stats(request: Request, session: Session = Depends(get_session)):
    clients = session.exec(select(Client)).all()
    client_manuf = Counter(
        c.manufacturer for c in clients if c.manufacturer
    ).most_common(10)

    aps = session.exec(select(AP)).all()
    ap_manuf = Counter(
        a.manufacturer for a in aps if a.manufacturer
    ).most_common(10)

    return templates.TemplateResponse(
        request,
        "stats.html",
        {
            "client_manufacturers": client_manuf,
            "ap_manufacturers": ap_manuf,
            "total_clients": len(clients),
            "total_networks": len(aps),
        },
    )
