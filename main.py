from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqladmin import Admin
from sqlmodel import Session, func, select

from database import engine, create_db
from models import Client, AP
from routers import clients, networks, geolocation, stats


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db()
    yield


app = FastAPI(title="iSniff-GPS-ng", version="2.0.0", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")

app.mount("/static", StaticFiles(directory="static"), name="static")

admin = Admin(app, engine, title="iSniff-GPS-ng Admin")

app.include_router(clients.router)
app.include_router(networks.router)
app.include_router(geolocation.router)
app.include_router(stats.router)


@app.get("/", name="home")
def home(request: Request):
    with Session(engine) as session:
        client_count = session.exec(select(func.count()).select_from(Client)).one()
        network_count = session.exec(select(func.count()).select_from(AP)).one()
    return templates.TemplateResponse(
        request,
        "home.html",
        {"client_count": client_count, "network_count": network_count},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
