# ⚡ myCar.dashboard

> Self-hosted EV monitoring stack running on a Raspberry Pi — real-time SOC, charging sessions, GPS tracking, battery health, and ABRP integration.
>
> **Current vehicle: Polestar 2** (Long Range Single Motor, MY2027). Previously a VW ID.3 — the VW connectors are archived but fully preserved, see [Archived: VW ID.3](#archived-vw-id3).

![Stack](https://img.shields.io/badge/stack-Docker_Compose-2496ED?logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![MQTT](https://img.shields.io/badge/broker-Mosquitto-660066?logo=eclipsemosquitto&logoColor=white)
![SQLite](https://img.shields.io/badge/storage-SQLite-003B57?logo=sqlite&logoColor=white)
![Pi](https://img.shields.io/badge/runs_on-Raspberry_Pi-A22846?logo=raspberrypi&logoColor=white)

---

## Architecture

MQTT broker ← brand-specific connector → SQLite catcher → Streamlit dashboard. The connector is the only brand-specific piece: catcher and dashboard match MQTT topics by **suffix** (`LIKE '%<suffix>'`), so swapping vehicles means swapping one container.

---

## Services

| Service | Container | Description |
|---|---|---|
| `mosquitto` | `mycar_mosquitto` | MQTT broker — message bus for all vehicle data |
| `polestar` | `mycar_polestar` | Polestar connector — 10-min polling **+ live gRPC streams** (battery, GPS, odometer) |
| `sqlite_catcher` | `mycar_sqlite_catcher` | Subscribes to all MQTT topics and persists to SQLite (`database/polestar_data.db`) |
| `dashboard` | `mycar_dashboard` | Streamlit web dashboard on port 8502 |
| `eudata`, `vwcarnet` | — | **Archived** VW ID.3 connectors, commented out in `docker-compose.yml` |

---

## Data Source: Polestar (unofficial)

Unlike VW, Polestar offers **no official, EU-Data-Act-style free data portal** (as of August 2026). This stack uses [unofficial-polestar-api](https://github.com/kildahldev/unofficial-polestar-api) — a reverse-engineered async Python client for the same gRPC APIs ("C3" / Volvo Cars Cloud Connectivity) the official mobile app uses.

**Consequences to be aware of:**

- The API can change or drop fields **without notice**. The connector is built defensively: a missing field drops that one topic, never the poll cycle; errors are reported on `polestar/api_status`.
- The library keeps **long-lived streams** open for real-time updates. Impact on the car's 12V battery is unclear (per upstream docs) — observe during the first weeks. Streams can be disabled via `POLESTAR_STREAMS=` (empty) in `docker-compose.yml`.
- Reverse-engineered API use is tolerated but not sanctioned; account restrictions are theoretically possible.

**What's available (far more than the VW EU Data Act portal ever gave us):**

| Field | Available |
|---|---|
| State of Charge, range, charging state/power/current/voltage | ✅ (live stream) |
| AC/DC charge type, target SOC, amp limit, time-to-full | ✅ |
| GPS position, speed, heading, altitude | ✅ (live stream) |
| Odometer, trip meters | ✅ (live stream) |
| Doors / windows / lock / hood / tailgate | ✅ |
| Tyre pressures, 12V battery warning, service intervals | ✅ |
| Climate state, outside temperature | ✅ |
| Battery temperature | ❌ (outside temp used as SoH-correction proxy) |
| **Update latency** | **Real-time (streams) + 10-min polls** |

---

## ABRP Integration

The connector pushes SOC, charging state/power, GPS position, speed and odometer to [A Better Route Planner](https://abetterrouteplanner.com) after every successful poll. Set your ABRP user token in `.env` to enable.

---

## Setup

### 1. Prerequisites

- Raspberry Pi (tested on Pi 5, aarch64) with Docker + Docker Compose
- Polestar ID account with the vehicle paired (the car must have completed handover/pairing — before that, the API returns an empty vehicle list and the connector reports `Kein Fahrzeug im Konto`)

### 2. Clone & configure

```bash
git clone https://github.com/yourusername/myCar.git
cd myCar
cp .env.example .env
```

Edit `.env`:

```env
POLESTAR_USERNAME=your@email.com
POLESTAR_PASSWORD=yourpassword
VIN=YSMXXXXXXXXXXXXXX
MQTT_USER=mqttuser
MQTT_PASSWORD=mqttpassword
ABRP_TOKEN=your-abrp-token          # optional
```

### 3. Verify auth before starting the stack (recommended)

```bash
python3 -m venv /tmp/ps-test && /tmp/ps-test/bin/pip install unofficial-polestar-api
/tmp/ps-test/bin/python polestar/test_auth.py
```

This logs in, lists your vehicles and dumps every data domain — much easier to debug than inside Docker. See `DAY1.md` for the full delivery-day checklist.

### 4. Start the stack

```bash
docker compose up -d
```

Dashboard is available at `http://<pi-ip>:8502`

---

## Environment Variables

| Variable | Service | Description |
|---|---|---|
| `POLESTAR_USERNAME` | polestar | Polestar ID email |
| `POLESTAR_PASSWORD` | polestar | Polestar ID password |
| `VIN` | polestar, dashboard | Vehicle VIN (vehicle selection + dashboard topic scoping) |
| `POLL_INTERVAL_SECONDS` | polestar | Poll interval in seconds (default: 600) |
| `POLESTAR_STREAMS` | polestar | Comma list of live streams (`battery,location,odometer`; empty = polling only) |
| `TOKEN_STORE_PATH` | polestar | Auth token cache (persisted in `polestar/state/`, gitignored) |
| `MQTT_USER` / `MQTT_PASSWORD` | all | MQTT broker credentials |
| `ABRP_TOKEN` / `ABRP_API_KEY` | polestar | ABRP telemetry (optional) |
| `DB_PATH` | catcher, dashboard | SQLite path (default `/data/polestar_data.db`) |

---

## MQTT Topic Structure

All topics use the pattern `<source>/vehicles/<VIN>/<suffix>`. The catcher stores every message; the dashboard queries by suffix, so `polestar/`, `eudata/` and `vwcarnet/` sources all work transparently.

```
polestar/vehicles/<VIN>/drives/primary/level        # SOC %
polestar/vehicles/<VIN>/drives/primary/range        # Range km
polestar/vehicles/<VIN>/odometer                    # Odometer km
polestar/vehicles/<VIN>/charging/state              # charging | off | invalid (normalized)
polestar/vehicles/<VIN>/charging/state_raw          # raw API enum (idle, done, smart_charging, …)
polestar/vehicles/<VIN>/charging/power              # kW
polestar/vehicles/<VIN>/charging/current            # A
polestar/vehicles/<VIN>/charging/voltage            # V
polestar/vehicles/<VIN>/charging/type               # ac | dc | wireless | none
polestar/vehicles/<VIN>/charging/connector          # connected | disconnected | fault
polestar/vehicles/<VIN>/charging/settings/target_level     # Target SOC %
polestar/vehicles/<VIN>/charging/settings/maximum_current  # A
polestar/vehicles/<VIN>/charging/estimated_date_reached    # ISO timestamp
polestar/vehicles/<VIN>/location/{lat,lon,speed,heading,altitude,timestamp}
polestar/vehicles/<VIN>/parked_location/{lat,lon,timestamp}
polestar/vehicles/<VIN>/garage/<VIN>/state          # parked | charging | driving
polestar/vehicles/<VIN>/garage/<VIN>/connection_state
polestar/vehicles/<VIN>/exterior/{lock,doors/*,windows/*,hood,tailgate,sunroof,tank_lid}
polestar/vehicles/<VIN>/health/{tyres/*,battery_12v_warning,days_to_service,…}
polestar/vehicles/<VIN>/climatization/{state,remaining_time}
polestar/vehicles/<VIN>/availability/usage_mode     # driving | inactive | …
polestar/vehicles/<VIN>/outside_temperature         # °C
polestar/vehicles/<VIN>/trip/{manual_km,auto_km}
polestar/last_update                                # ISO timestamp of last publish
polestar/api_status                                 # ok | Auth-Fehler | API-Fehler | Kein Fahrzeug im Konto | …
```

---

## Project Structure

```
myCar/
├── docker-compose.yml
├── DAY1.md                     # delivery-day checklist
├── .env                        # credentials (not committed)
│
├── polestar/                   # Polestar connector (active)
│   ├── connector.py            # poll loop + live streams → MQTT + ABRP push
│   ├── mapping.py              # API models → MQTT topics (defensive)
│   ├── test_auth.py            # standalone auth/data smoke test (run outside Docker)
│   ├── tests/                  # mapping unit tests (run without a car)
│   ├── state/                  # auth token cache (gitignored)
│   ├── Dockerfile
│   └── requirements.txt
│
├── eudata/                     # VW EU Data Act connector (archived)
├── vwcarnet/                   # volkswagencarnet connector (archived)
│
├── catcher/                    # MQTT → SQLite persistence
├── dashboard/                  # Streamlit dashboard (Übersicht, Ladevorgänge, Fahrleistung)
├── database/                   # SQLite files: polestar_data.db + archived id3_data.db*
└── mosquitto/                  # MQTT broker config
```

---

## Historical Data

Each vehicle gets its **own SQLite file** so odometer/SOC histories never mix:

- `database/polestar_data.db` — Polestar 2 (since Sept 2026)
- `database/id3_data.db` + `id3_data.db.archived-20260708` — VW ID.3 (March–July 2026, incl. WeConnect era). To browse it, point the dashboard at it temporarily: `DB_PATH=/data/id3_data.db` (+ ID.3 `VIN` and `BATTERY_KWH = 58`).

---

## Battery Health (SoH) (experimental!)

The dashboard estimates State of Health from real charging session data: energy delivered (∫ charging power dt) divided by the SOC delta, compared against the **79 kWh usable** capacity (82 kWh gross). Requires sessions with ≥ 20% SOC delta and ≥ 3 power readings; estimates are normalized to 25 °C using outside temperature as pack-temperature proxy. The live battery stream makes power sampling far denser than the old 15-min VW polling — SoH quality should improve accordingly.

---

## Adapting for Other Vehicles

- **VIN**: set in `.env` (no source edits needed).
- **Battery capacity**: `BATTERY_KWH` in `dashboard/pages/uebersicht.py`, `laden.py`, `trips.py`. Use **net/usable** capacity — Polestar 2 LR = 79 (82 gross), Polestar 2 Standard = 67, VW ID.3 Pro = 58.
- **Electricity cost**: `COST_AC` / `COST_DC` (€/kWh) in `uebersicht.py` and `laden.py`.
- **Other Polestar/Volvo models** should work as-is via `unofficial-polestar-api` (same C3 backend).

---

## Archived: VW ID.3

The stack originally tracked a VW ID.3 (sold 2026). Full history in `ARCHIVED.md`. Short version:

- **`vwcarnet/`** used the unofficial WeConnect API via [volkswagencarnet](https://github.com/robinostlund/volkswagencarnet) — VW broke it on 27 May 2026.
- **`eudata/`** used VW's free, official [EU Data Act portal](https://eu-data-act.drivesomethinggreater.com) — legally mandated, but 15-min polling without GPS; from June 2026 charging power was delivered so sparsely that charge detection and SoH estimation became impossible, so the stack was archived on 2026-07-08 until the Polestar arrived.

Both connectors remain in the repo (commented out in `docker-compose.yml`) as reference implementations — the eudata OIDC flow in particular may be useful to others, since every EU carmaker must offer a comparable Data Act portal.

---

## Credits

This project builds on the work of several open source projects and communities:

### [unofficial-polestar-api](https://github.com/kildahldev/unofficial-polestar-api)
The active Polestar connector wraps this async Python client by [@kildahldev](https://github.com/kildahldev), which reverse-engineered the C3/Volvo Cloud Connectivity gRPC APIs used by the official app — including live streams for battery, location and odometer. MIT licensed.

### [carconnectivity](https://github.com/tillsteinbach/carconnectivity)
The original data stack this project was built on. [@tillsteinbach](https://github.com/tillsteinbach)'s `carconnectivity-mqtt` image handled VW WeConnect API polling and MQTT publishing from day one — the MQTT topic structure and SQLite schema are inherited from that foundation.

### [hass-vw-eu-data-act](https://github.com/cgerke/hass-vw-eu-data-act)
The archived `eudata/api.py` OIDC flow is a standalone adaptation of this Home Assistant integration by [@cgerke](https://github.com/cgerke). MIT licensed.

### [volkswagencarnet](https://github.com/robinostlund/volkswagencarnet)
The archived `vwcarnet/` service uses this library by [@robinostlund](https://github.com/robinostlund) and contributors. MIT licensed.

### Community
Authentication flows, field mappings, and API behavior were pieced together from Home Assistant community discussions, upstream issue trackers, and EV enthusiast forums. Neither VW nor Polestar provide official developer documentation for these APIs.

---

## License

MIT — do whatever you want with it.
