# Tag-1-Checkliste: Polestar 2 Übernahme (≈ Mitte September 2026)

**Stand 23.08.2026: Alles ist verifiziert, der Connector ist bewusst gestoppt.**
Auth wurde mit den echten Credentials erfolgreich getestet, das Fahrzeug ist im
Konto sichtbar (MY2027); vor der Kopplung liefern alle Abfragen
`PERMISSION_DENIED`, deshalb bleibt der Connector bis zur Übergabe aus, um kein
wochenlanges Fehlermuster auf dem Konto zu erzeugen. Mosquitto, Catcher und
Dashboard laufen weiter (Dashboard: `http://motherpi:8502`).

## Am Übergabetag

1. **Sobald das Auto gekoppelt ist, Connector starten:**
   ```bash
   cd ~/docker/myCar && docker compose up -d polestar
   ```
   Dann Logs ansehen:
   ```bash
   docker logs -f mycar_polestar
   ```
   Erwartung: `Poll: published NN MQTT topics` und `api_status = ok`,
   Streams verbinden sich (`Stream battery: opening` ohne Fehler danach).
   Kommt noch `Kein Fahrzeugzugriff (noch nicht gekoppelt?)`: Kopplung ist
   serverseitig noch nicht durch — einfach den nächsten 10-min-Poll abwarten.

2. **Datendump ziehen und Annahmen prüfen:**
   ```bash
   /tmp/ps-test/bin/python polestar/test_auth.py   # venv ggf. neu anlegen, siehe README
   ```

   | Annahme | Wo | Prüfen anhand |
   |---|---|---|
   | `power_watts`-Vorzeichen beim Laden (Mapping erzwingt positive kW) | `polestar/mapping.py`, `battery_topics` | Während einer Ladung: Größenordnung und Vorzeichen im Dump ansehen |
   | `time_to_full` ist in **Minuten** | `polestar/mapping.py` | Beim Laden mit der Polestar-App vergleichen |
   | `avg_consumption`-Einheit (vermutlich kWh/100km) | Seite „Fahrleistung“ → Bordcomputer | Mit Bordcomputer im Auto vergleichen |
   | `get_connectivity` lieferte vor der Kopplung `UNIMPLEMENTED` (Backend kennt die Methode nicht) | Seite „Fahrzeug“ → Verbindung | Falls nach Kopplung weiterhin leer: Feld bleibt einfach „—“, kein Handlungsbedarf |

3. **Dashboard prüfen:** `http://<pi-ip>:8502`
   - Übersicht: SOC-Gauge, Reichweite, Außentemperatur, Verriegelung, API „ok“
   - Fahrzeug: Türen/Fenster, Reifendruck, 12V, Service
   - Fahrleistung: GPS-Karte + Bordcomputer-Werte

4. **Erste Ladung / erste Fahrt verifizieren:**
   - Ladung: `charging/state` → `charging`, Ladekurve unter „Ladevorgänge“,
     Session-Erkennung mit plausiblen kWh/Kosten, AC/DC korrekt
   - Fahrt: Status „Unterwegs“ (+ km/h im Banner), GPS-Track, Odometer zählt

## Danach / Beobachten

- **12V-Batterie** in den ersten Wochen beobachten (Seite „Fahrzeug“ zeigt die
  12V-Warnung). Falls auffällig: `POLESTAR_STREAMS=` (leer) in
  `docker-compose.yml` setzen und `docker compose up -d polestar`.
- ABRP: Fahrzeugmodell in ABRP auf Polestar 2 LR SM umstellen (Token bleibt).
- Wenn alles stabil läuft: diese Datei löschen oder in `ARCHIVED.md` vermerken.
