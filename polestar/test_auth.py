"""Standalone auth & data smoke test — run OUTSIDE the container.

Verifies that the Polestar login works and (once the car is paired) dumps
every data domain the connector will poll, so field values can be checked
against reality before the full stack goes live.

Usage:
    python3 -m venv /tmp/ps-test && /tmp/ps-test/bin/pip install unofficial-polestar-api
    POLESTAR_USERNAME=you@example.com POLESTAR_PASSWORD=... \
        /tmp/ps-test/bin/python polestar/test_auth.py

Reads credentials from the environment (or ../.env as fallback).
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path


def _load_dotenv_fallback() -> None:
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.split("#")[0].strip())


async def main() -> int:
    _load_dotenv_fallback()
    email = os.environ.get("POLESTAR_USERNAME", "")
    password = os.environ.get("POLESTAR_PASSWORD", "")
    if not email or not password:
        print("POLESTAR_USERNAME / POLESTAR_PASSWORD not set (env or ../.env)")
        return 1

    from polestar_api import PolestarApi

    print(f"→ Login als {email} ...")
    async with PolestarApi(email=email, password=password) as api:
        print("✓ Auth erfolgreich")

        vehicles = await api.get_vehicles()
        if not vehicles:
            print("⚠ Kein Fahrzeug im Konto — Auth funktioniert, aber das Auto "
                  "ist noch nicht gekoppelt. Nach der Übernahme erneut ausführen.")
            return 0

        for v in vehicles:
            print(f"\n✓ Fahrzeug: {v.vin} — {getattr(v, 'model_name', '?')} "
                  f"(MY{getattr(v, 'model_year', '?')}, "
                  f"Kennzeichen: {getattr(v, 'registration_no', '?')})")

        car = vehicles[0]
        getters = [
            "get_battery", "get_odometer", "get_location", "get_parked_location",
            "get_exterior", "get_health", "get_climate", "get_connectivity",
            "get_availability", "get_target_soc", "get_amp_limit", "get_weather",
        ]
        print("\n── Datendump (alle Domains, die der Connector pollt) ──")
        for name in getters:
            try:
                result = await getattr(car, name)()
                print(f"\n=== {name} ===\n{result!r}")
            except Exception as e:
                print(f"\n=== {name} ===\n✗ FEHLER: {type(e).__name__}: {e}")

        print("\n── Wichtig fürs Feld-Mapping prüfen (siehe DAY1.md) ──")
        try:
            b = await car.get_battery()
            if b:
                print(f"power_watts       = {b.power_watts}  (Vorzeichen beim Laden?)")
                print(f"time_to_full      = {b.time_to_full}  (Minuten?)")
                print(f"avg_consumption   = {b.avg_consumption}  (Einheit?)")
                print(f"charging_status   = {b.charging_status!r}")
                print(f"charging_type     = {b.charging_type!r}")
        except Exception as e:
            print(f"Battery-Check fehlgeschlagen: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
