# iSniff-GPS-ng Migration Spec

## Goals

1. **Python 3** — drop all Python 2-isms, target 3.10+
2. **Modern web framework** — replace Django 1.7 with FastAPI + Jinja2 + SQLModel
3. **Keep full feature parity** with the original iSniff-GPS

---

## Framework Choice: FastAPI

| Original (Django 1.7) | Replacement |
|---|---|
| Django ORM models | **SQLModel** (SQLAlchemy + Pydantic, very similar model syntax) |
| Django views (CBV/FBV) | **FastAPI** route functions |
| `urls.py` | FastAPI `APIRouter` + decorators |
| Django templates (Jinja-compatible) | **Jinja2** (Jinja2Templates in FastAPI, ~identical syntax) |
| `manage.py runserver` | **Uvicorn** ASGI server |
| Django migrations | **Alembic** migrations |
| Django admin | **SQLAdmin** (drop-in admin UI for SQLModel/SQLAlchemy) |
| Django staticfiles | FastAPI `StaticFiles` mount |
| WSGI | **ASGI** (enables async packet capture integration) |

FastAPI was chosen because:
- Zero Django magic; routes are plain decorated functions
- SQLModel models look nearly identical to Django models
- Jinja2 templates are a superset of Django's template language
- Native async support enables direct integration with the Scapy capture loop
- Auto-generated OpenAPI docs for all AJAX/API endpoints
- Huge security-tool community adoption

---

## Python 2 → 3 Change Inventory

| Pattern | Old | New |
|---|---|---|
| Print | `print 'x'` | `print('x')` |
| String lower | `from string import lower; lower(x)` | `x.lower()` |
| URL decode | `from urllib import unquote` | `from urllib.parse import unquote` |
| Unicode type | `unicode`, `__unicode__` | `str`, `__str__` |
| Dict key indexing | `d.keys()[0]` | `next(iter(d))` |
| Relative imports | `from models import *` | `from .models import *` |
| Protobuf | `protobuf==2.6.1` | `protobuf>=4.0` (regenerate `*_pb2.py`) |
| Scapy | Old Scapy 2.x | `scapy>=2.5` (Python 3 native) |
| `long` type | `isinstance(x, long)` | `isinstance(x, int)` |
| Binary strings | `chr(n)` for wire bytes | `bytes([n])` |
| Pickle DB field | `django-picklefield` | JSON column via SQLModel `Field(sa_column=...)` |

---

## Route Mapping (Django → FastAPI)

| Django URL | Method | FastAPI Route |
|---|---|---|
| `/` | GET | `GET /` |
| `/clients/` | GET | `GET /clients` |
| `/client/<mac>/` | GET | `GET /clients/{mac}` |
| `/networks/` | GET | `GET /networks` |
| `/network/<ssid>/` | GET | `GET /networks/{ssid}` |
| `/apple-wloc/` | GET | `GET /geolocation/apple-wifi` |
| `/apple-wloc/<bssid>/` | GET | `GET /geolocation/apple-wifi/{bssid}` |
| `/apple-mobile/<cellid>/` | GET | `GET /geolocation/apple-cell/{cellid}` |
| `/apple-mobile-lte/<cellid>/` | GET | `GET /geolocation/apple-cell-lte/{cellid}` |
| `/locateSSID/` | GET | `GET /geolocation/wigle` |
| `/locateSSID/<ssid>/` | GET | `GET /geolocation/wigle/{ssid}` |
| `/updateSSID` | POST | `POST /geolocation/update` |
| `/savedb/<name>/` | GET | `POST /db/save/{name}` |
| `/loaddb/<name>/` | GET | `GET /db/load/{name}` |
| `/stats/` | GET | `GET /stats` |
| `/admin/` | ALL | `/admin/` (SQLAdmin) |

---

## Data Model Mapping

### Client (unchanged fields)

```python
class Client(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    mac: str = Field(index=True, unique=True)
    name: Optional[str] = None
    comment: Optional[str] = None
    manufacturer: Optional[str] = None
    last_seen: Optional[datetime] = None
    probed_networks: List["AP"] = Relationship(back_populates="probing_clients",
                                               link_model=ClientAPLink)
```

### AP (unchanged fields)

```python
class AP(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    ssid: Optional[str] = None
    bssid: str = Field(index=True, unique=True)
    name: Optional[str] = None
    comment: Optional[str] = None
    manufacturer: Optional[str] = None
    last_probed: Optional[datetime] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    address: Optional[str] = None
    probing_clients: List["Client"] = Relationship(back_populates="probed_networks",
                                                   link_model=ClientAPLink)
```

### Location (unchanged fields)

```python
class Location(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    ap_id: Optional[int] = Field(default=None, foreign_key="ap.id")
    lat: float
    lon: float
    source: str   # "apple" | "wigle" | "manual"
    comment: Optional[str] = None
```

### PointDB — replace pickle with JSON

```python
class PointDB(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    data: str  # JSON blob (replaces pickled dict)
```

---

## Project File Structure

```
isniffgps-ng/
├── SPEC.md                  ← this file
├── requirements.txt
├── main.py                  ← FastAPI app + Uvicorn entry point
├── config.py                ← settings (env-vars based, replaces settings.py)
├── database.py              ← SQLModel engine + session dependency
├── models.py                ← SQLModel table models
├── routers/
│   ├── __init__.py
│   ├── clients.py           ← /clients routes
│   ├── networks.py          ← /networks routes
│   ├── geolocation.py       ← /geolocation routes (Apple + Wigle)
│   └── stats.py             ← /stats route
├── services/
│   ├── __init__.py
│   ├── wloc.py              ← Apple WiFi/cell geolocation (ported from original)
│   ├── wigle_api.py         ← Wigle.net API wrapper (ported from original)
│   └── capture.py           ← Scapy packet capture (ported from iSniff_import.py)
├── templates/               ← Jinja2 HTML templates
│   ├── base.html
│   ├── home.html
│   ├── client_list.html
│   ├── client_detail.html
│   ├── network_list.html
│   ├── network_detail.html
│   ├── apple_wifi.html
│   ├── apple_cell.html
│   ├── wigle.html
│   └── stats.html
├── static/
│   ├── jquery-2.1.1.min.js  ← copied from original
│   ├── bluff-min.js
│   ├── js-class.js
│   ├── ajax-loader.gif
│   ├── wifi.png
│   ├── flag.png
│   └── locate.png
├── proto/                   ← protobuf definitions + generated code
│   ├── __init__.py
│   ├── BSSIDApple.proto     ← updated with syntax = "proto2"
│   ├── BSSIDApple_pb2.py    ← generated by protoc 35.0
│   ├── GSM.proto            ← updated with syntax = "proto2"
│   └── GSM_pb2.py           ← generated by protoc 35.0
├── migrations/              ← Alembic migration scripts
│   └── env.py
├── alembic.ini
├── SETUP.md                 ← getting started + API key instructions
└── color.py                 ← ported from original (py3 fixes)
```

---

## Dependency Changes

### Remove
- `django==1.7.1`
- `django-picklefield`

### Add
- `fastapi>=0.110`
- `uvicorn[standard]>=0.29`
- `sqlmodel>=0.0.16`
- `jinja2>=3.1`
- `python-multipart>=0.0.9`
- `alembic>=1.13`
- `sqladmin>=0.16`
- `aiofiles>=23.0`

### Keep / Update
- `requests>=2.31`
- `protobuf>=4.25`
- `dnslib>=0.9`
- `wigle>=0.1`
- `netaddr>=0.9`
- `scapy>=2.5`

---

## Migration Phases

### Phase 1 — Scaffold & Dependencies ✅
- [x] Create project structure
- [x] Write `requirements.txt`
- [x] Write `main.py`, `config.py`, `database.py`, `models.py`
- [x] Write Alembic `env.py` and `alembic.ini`
- [x] `.env.example` with all required keys documented

### Phase 2 — Port Services ✅
- [x] Port `wloc.py` to Python 3 (bytes literals, `bytes([n])`, no `unicode` type)
- [x] Port `wigle_api.py` to Python 3
- [x] Port `capture.py` (from `iSniff_import.py`) to Python 3 + SQLModel
- [x] Copy `.proto` files to `proto/`, add `syntax = "proto2";`
- [x] Regenerate `*_pb2.py` with protoc 35.0 (protobuf 7.35)
- [x] Fix `wloc.py` import to use `from proto import ...`

### Phase 3 — Routes & Templates ✅
- [x] Implement all routers under `routers/`
- [x] Port all templates from Django → Jinja2
- [x] Replace `eval()` AJAX handlers with `JSON.parse()` + `<script type="application/json">`
- [x] Wire up static files (copied from original)
- [x] Add `home.html` with live client/network counts

### Phase 4 — Admin & DB ✅
- [x] SQLAdmin wired into `main.py`
- [x] Alembic `env.py` targeting SQLModel metadata

### Phase 5 — Integration Testing 🔄
- [x] `pip install -r requirements.txt` in a clean venv — clean
- [x] `python main.py` — server starts, DB auto-created
- [x] All 10 web routes return HTTP 200
- [x] Home page renders live DB counts
- [x] Static files (CSS, jQuery) serve correctly
- [x] OpenAPI docs at /docs list all 15 routes
- [ ] Test Apple wloc queries with a real BSSID
- [ ] Test Wigle lookup with a known SSID
- [ ] Test capture against a sample pcap
- [ ] Verify map visualizations render correctly with keys set

**Issues found and fixed during testing:**
- `wigle>=0.1` — pip package only at 0.0.4 and uses deprecated v1 API; replaced with direct Wigle v2 API calls via `requests`
- `TemplateResponse(name, context)` — Starlette 1.3 changed signature to `TemplateResponse(request, name, context)`; updated all callers
- `on_event("startup")` — deprecated in FastAPI 0.110+; replaced with `lifespan` context manager
- `templates/base.html` — missing `{% block head %}` for map pages; jQuery path corrected; `css/style.css` created

---

## Security Notes — Fixed in ng

| Original issue | ng fix |
|---|---|
| CSRF middleware disabled | FastAPI has no CSRF by default for JSON APIs; add `starlette-csrf` if form submissions are added |
| Hardcoded `SECRET_KEY` in settings.py | Moved to `.env` / environment variable |
| `eval()` in AJAX success handlers | Replaced with `JSON.parse(document.getElementById(...).textContent)` |
| DOM XSS in filter/results innerHTML | Results written with `.textContent` (not `.innerHTML`) |
| Admin with no auth | SQLAdmin — add auth via `sqladmin.authentication.AuthenticationBackend` |
