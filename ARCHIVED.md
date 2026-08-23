# myCar — VW-ID.3-Stack ARCHIVED (2026-07-08)

> **Update 2026-08-23:** Der Stack wurde für den Polestar 2 wiederbelebt
> (neuer Connector `polestar/`, frische DB `database/polestar_data.db`).
> Dieses Dokument beschreibt nur noch das VW-ID.3-Archiv; die alten
> eudata/vwcarnet-Services liegen auskommentiert in `docker-compose.yml`,
> die Original-Compose-Datei der VW-Ära in `docker-compose.yml.archived`.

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
