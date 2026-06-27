import requests
from config import settings

_WIGLE_SEARCH = "https://api.wigle.net/api/v2/network/search"


def _headers() -> dict:
    return {
        "Authorization": f"Basic {settings.wigle_api_key}",
        "Accept": "application/json",
    }


def search_ssid(ssid: str = "", bssid: str = "", max_results: int = 100) -> dict:
    """Return {label: (lat, lon)} for matching networks."""
    params: dict = {}
    if ssid:
        params["ssid"] = ssid
    if bssid:
        params["netid"] = bssid

    apdict: dict = {}
    first = 1
    while len(apdict) < max_results:
        params["first"] = first
        r = requests.get(_WIGLE_SEARCH, headers=_headers(), params=params)
        r.raise_for_status()
        data = r.json()
        if not data.get("success"):
            raise RuntimeError(f"Wigle error: {data.get('message', 'unknown')}")

        results = data.get("results", [])
        if not results:
            break

        count = 0
        for result in results:
            lat = float(result["trilat"])
            lon = float(result["trilong"])
            ssid_r = result.get("ssid", "")
            bssid_r = result.get("netid", "")
            label = f"{ssid_r} [{bssid_r}] [{len(apdict) + 1}]"
            apdict[label] = (lat, lon)
            count += 1
            if len(apdict) >= max_results:
                break

        if count < 100:  # Wigle page size
            break
        first = data.get("last", first + count) + 1

    return apdict
