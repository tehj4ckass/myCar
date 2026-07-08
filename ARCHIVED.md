# myCar — ARCHIVED (2026-07-08)

## Grund

Die EU Data Act API liefert nur noch 15-Minuten-Polling-Daten. Ladeleistung (charging/power) wird kaum noch erfasst, Ladevorgänge sind nicht mehr zuverlässig detektierbar, SoH-Berechnung seit Juni 2026 praktisch unmöglich.

## Datenbestand

- 27.877 MQTT-Nachrichten (März–Juli 2026, ~4 Monate)
- 35 Ladevorgänge, davon 22 mit SoH-Schätzung
- Letzter verwertbarer SoH: Juni 2026 (~84% temperatur-korrigiert)
- DB gesichert: `database/id3_data.db.archived-20260708`

## Wiederbelebung

Falls bessere Datenquelle verfügbar wird (OBD-Dongle, VW-API-Fix):
1. `mv docker-compose.yml.archived docker-compose.yml`
2. `docker compose up -d`
3. DB ist unter `database/id3_data.db`
