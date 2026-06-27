from datetime import datetime
from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship


class ClientAPLink(SQLModel, table=True):
    client_id: Optional[int] = Field(default=None, foreign_key="client.id", primary_key=True)
    ap_id: Optional[int] = Field(default=None, foreign_key="ap.id", primary_key=True)


class Client(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    mac: str = Field(index=True, unique=True)
    name: Optional[str] = None
    comment: Optional[str] = None
    manufacturer: Optional[str] = None
    last_seen: Optional[datetime] = None

    probed_networks: List["AP"] = Relationship(
        back_populates="probing_clients", link_model=ClientAPLink
    )

    def __str__(self) -> str:
        return self.name or self.mac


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

    probing_clients: List["Client"] = Relationship(
        back_populates="probed_networks", link_model=ClientAPLink
    )
    locations: List["Location"] = Relationship(back_populates="ap")

    def __str__(self) -> str:
        return self.ssid or self.bssid


class Location(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    ap_id: Optional[int] = Field(default=None, foreign_key="ap.id")
    lat: float
    lon: float
    source: str  # "apple" | "wigle" | "manual"
    comment: Optional[str] = None

    ap: Optional[AP] = Relationship(back_populates="locations")


class PointDB(SQLModel, table=True):
    """Replaces django-picklefield with JSON storage."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    data: str  # JSON blob
