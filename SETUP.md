# iSniff-GPS-ng Setup Guide

## Quick reference — what keys you need

| Key | Required for | Where to get it |
|---|---|---|
| `SECRET_KEY` | Session security | Generate locally (one command below) |
| `WIGLE_API_KEY` | SSID geolocation lookup | Free account at wigle.net |
| `GOOGLE_MAPS_API_KEY` | Interactive map tiles | Google Cloud Console (billing required, $200/mo free credit) |

All three live in a single file called `.env` in the **project root directory**
(`isniffgps-ng/.env`). Create it once and the app reads it on every start.

---

## Step 1 — Install dependencies

```bash
cd isniffgps-ng
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

---

## Step 2 — Create your .env file

Copy the template, then edit the copy:

```bash
cp .env.example .env
```

Open `.env` in any text editor. It looks like this:

```ini
SECRET_KEY=change-me-in-production
DATABASE_URL=sqlite:///isniff.db
WIGLE_API_KEY=
GOOGLE_MAPS_API_KEY=
```

Fill it in as you complete each section below. A finished `.env` looks like:

```ini
SECRET_KEY=a3f8c2d91e4b7a056f3c8d2e1b4a7f9c0e3d6b8a2f5c1d4e7b0a3f6c9d2e5b8
DATABASE_URL=sqlite:///isniff.db
WIGLE_API_KEY=dXNlcm5hbWU6YXBpdG9rZW5oZXJl
GOOGLE_MAPS_API_KEY=AIzaSyD-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

> `.env` is listed in `.gitignore` — it will never be accidentally committed.

---

## Step 3 — Generate a SECRET_KEY

Run this once and paste the output into `.env`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## Step 4 — Get your Wigle API key

Wigle.net is a crowd-sourced WiFi geolocation database. iSniff-GPS-ng uses it
to look up where an SSID has been seen geographically.

### 4a — Create a free Wigle account

1. Go to **https://wigle.net**
2. Click **Register** (top-right corner)
3. Fill in a username, email, and password — no payment required

### 4b — Get your API token

1. Log in to wigle.net
2. Click your **username** in the top-right → select **Account**
3. Scroll down to the section labelled **API Token**
4. Click the **Show my token** button
5. You will see a table with three rows:

   | Field | Example value |
   |---|---|
   | API Name | `AIDxxxxxxxxxxxxxxxxxxxxx` |
   | API Token | `some-long-random-string` |
   | **Encoded for use** | `dXNlcm5hbWU6YXBpdG9rZW4=` |

6. Copy the **Encoded for use** value (the bottom row — the long base64 string)
7. Paste it into `.env`:

   ```ini
   WIGLE_API_KEY=dXNlcm5hbWU6YXBpdG9rZW4=
   ```

> **Why the encoded value?** Wigle v2 uses HTTP Basic Auth. The encoded value is
> `base64(api_name:api_token)` — Wigle pre-computes this for you on the Account
> page. Copy it exactly as shown; do not use the API Name or API Token separately.

> **Rate limits:** Free accounts get approximately 10 API queries per day.

### 4c — Verify the key works

With the venv active and `.env` filled in:

```bash
python3 -c "
from dotenv import load_dotenv; load_dotenv()
from services.wigle_api import search_ssid
results = search_ssid('linksys')
print(f'{len(results)} results found')
"
```

Expected output: `20 results found` (or similar — any non-error response confirms the key is valid).

If you see `401` or `Wigle error: unauthorized`, the key is wrong — re-copy the **Encoded for use** row, not the API Name row.

---

## Step 5 — Get your Google Maps API key

The Apple WiFi and cell tower geolocation pages show results on an interactive
Google Map with heatmap and drawing tools. A Maps API key is needed to load
the map tiles.

> **No key yet?** Skip this step — the app still works. Geolocation results
> appear in the data table below the (blank) map canvas. Add the key later
> when you want the map view.

### 5a — Create a Google Cloud project

1. Go to **https://console.cloud.google.com**
2. Sign in with any Google account
3. Click the project selector at the top-left → **New Project**
4. Give it a name (e.g. `isniffgps`) and click **Create**

### 5b — Enable the Maps JavaScript API

1. In the left menu go to **APIs & Services → Library**
2. Search for **Maps JavaScript API**
3. Click it, then click **Enable**

   > The Visualization library (heatmaps) and Drawing library (circles/polygons)
   > are loaded as optional libraries via the same API key — no separate enable needed.

### 5c — Create and restrict the API key

1. Go to **APIs & Services → Credentials**
2. Click **+ Create Credentials → API key**
3. A dialog shows your new key — copy it now
4. Click **Edit API key** (pencil icon) to add restrictions:

   **Application restrictions** (limits which websites can use the key):
   - Select **HTTP referrers (websites)**
   - Add: `http://localhost:8000/*`
   - If you deploy to a server later, also add that server's URL

   **API restrictions** (limits which APIs the key can call):
   - Select **Restrict key**
   - Check **Maps JavaScript API**
   - Click **Save**

5. Paste the key into `.env`:

   ```ini
   GOOGLE_MAPS_API_KEY=AIzaSyD-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```

### 5d — Billing note

Google Maps API requires a billing account (credit card on file), but includes
**$200 of free usage per month**. At typical research volumes (dozens of lookups,
not millions), you will never be charged. You can also set a budget alert at
$0.01 to get an email if any charge is ever about to occur.

To add a billing account: **Billing** in the Cloud Console left menu →
**Link a billing account**.

### 5e — Verify the key works

Load any Apple WiFi or cell geolocation result page in the browser. If the map
renders with tiles (not a grey box), the key is working.

If the map stays grey, open browser DevTools → Console. Common errors:

| Console error | Fix |
|---|---|
| `ApiNotActivatedMapError` | Go back to step 5b and enable Maps JavaScript API |
| `RefererNotAllowedMapError` | Add `http://localhost:8000/*` to the key's HTTP referrer restrictions |
| `InvalidKeyMapError` | Re-copy the key from Google Cloud Console Credentials page |
| No error, just grey | Check `GOOGLE_MAPS_API_KEY` is set in `.env` and the server was restarted after editing |

---

## Step 6 — Run the web server

```bash
python main.py
```

| URL | What it is |
|---|---|
| http://localhost:8000 | Main UI |
| http://localhost:8000/docs | Auto-generated API docs (OpenAPI) |
| http://localhost:8000/admin | Admin panel (browse/edit DB records) |

To stop: `Ctrl-C`

For production (multiple workers):

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

---

## Step 7 — Capture live traffic

Put your wireless adapter into monitor mode first:

```bash
sudo airmon-ng start wlan0      # creates mon0 or wlan0mon depending on driver
```

Then run the capture script as root (needs raw socket access):

```bash
sudo venv/bin/python services/capture.py -i mon0
```

Keep the web server running in a separate terminal — captured data appears in
the UI in real time.

To stop monitor mode when done:

```bash
sudo airmon-ng stop mon0
```

---

## Step 8 — Import a pcap file

If you have a previously recorded capture file:

```bash
venv/bin/python services/capture.py -r /path/to/capture.pcap
```

Root is not required for pcap replay (only for live capture).

---

## Advanced — Regenerating protobuf files

Only needed if you modify the Apple protocol definitions in `proto/`:

```bash
protoc --python_out=proto proto/BSSIDApple.proto proto/GSM.proto
mv proto/proto/*_pb2.py proto/
rmdir proto/proto
```

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| App won't start — `ModuleNotFoundError` | Not running from project root, or venv not active | `cd isniffgps-ng && source venv/bin/activate` |
| Map shows blank / grey tiles | Missing or misconfigured Maps API key | See Step 5e above |
| Wigle returns 0 results | Wrong key value, or daily limit hit | Use the **Encoded for use** row, not API Name; check wigle.net for daily quota |
| Wigle returns `401 Unauthorized` | Key is wrong or not yet saved | Re-copy encoded token; restart the app after editing `.env` |
| `ssl.SSLError` on Apple wloc | Apple's cert CN does not match the hostname | Expected — SSL verify is intentionally disabled for this endpoint |
| `scapy` errors on capture | Not running as root, or interface not in monitor mode | `sudo venv/bin/python services/capture.py -i mon0` |
| `OperationalError: no such table` | DB not yet initialised | Restart the server (auto-creates on startup) or run `alembic upgrade head` |
| Changes to `.env` not taking effect | Server was not restarted after editing | Stop with `Ctrl-C` and restart `python main.py` |
