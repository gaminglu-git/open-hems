# Open-HEMS

Schlanke, 100 % lokale Home-Assistant Custom Integration (HACS-kompatibel) zur kosteneffizienten, herstellerunabhängigen Steuerung von PV-Überschuss, dynamischen Strompreisen (§ 41a EnWG) und § 14a-EnWG-Dimmsignalen (BK6-22-300) inklusive Hybrid-Testbed.

## Architekturüberblick

- **`custom_components/open_hems/`**: Native Home-Assistant-Integration (`DataUpdateCoordinator`, grafischer `ConfigFlow` / `OptionsFlow`, deutsche Übersetzung).
- **`engine.py`**: Reine Python-Regelungslogik (3-Stufen-Heuristik, GZF-Berechnung, Hysterese, Anti-Takten, Watchdog-Fail-Safe, Abschaltschutz), komplett entkoppelt von Home Assistant Core.
- **`logger.py`**: Strukturiertes JSONL-Messlogging (`open_hems_metrics.jsonl` im HA-Config-Verzeichnis) zur Auswertung von Schaltlatenzen, Eigenverbrauch und Stromkosten.
- **`testbed/`**: Python-basierter Modbus-TCP-Simulator (`pymodbus`), Typtag-CSV-Profile (Sommer/Winter) und ESPHome-Konfiguration für den ESP32-§ 14a-Steuerbox-Emulator.

## Installation in Home Assistant (HACS / Lokal)

1. Den Ordner `custom_components/open_hems` in das Home-Assistant-Verzeichnis `<config>/custom_components/open_hems` kopieren (oder via HACS als Custom Repository einbinden).
2. Home Assistant neu starten.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **Open-HEMS** suchen und die gewünschten Entitäten per Dropdown auswählen (Zero-Code-Onboarding).

## Hybrid-Testbed starten

Abhängigkeiten installieren:

```bash
pip install -r requirements_test.txt
```

Modbus-TCP-Simulator im jeweiligen Experiment-Modus (`A`, `B` oder `C`) starten:

```bash
# Modus B: Open-HEMS (lokal)
python testbed/modbus_simulator/simulation_loop.py \
  --mode B \
  --profile testbed/profiles/summer_typday.csv \
  --speedup 60

# Modus C: Emuliertes Cloud-HEMS (3 s Latenz + Internet-Trennung ab Minute 780)
python testbed/modbus_simulator/simulation_loop.py \
  --mode C \
  --profile testbed/profiles/summer_typday.csv \
  --speedup 60 \
  --cloud-latency-ms 3000 \
  --offline-at-minute 780
```

## Automatisierte Unit-Tests

```bash
pytest
```
