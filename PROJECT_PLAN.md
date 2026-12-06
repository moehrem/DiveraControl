# Projektplan: Optionale DIVERA-Kalenderfilter

**Repository:** [Bhomas86/DiveraControl](https://github.com/Bhomas86/DiveraControl)  
**Arbeitsbranch:** `feature/calendar-filters` (Basis: `dev`)  
**Ziel für Pull Request:** [moehrem/DiveraControl](https://github.com/moehrem/DiveraControl), Branch `dev`  
**Feature Request:** [moehrem/DiveraControl#180](https://github.com/moehrem/DiveraControl/issues/180)  
**Stand:** 06.12.2026 · AP-01 bis AP-03 implementiert und isoliert getestet; HA-Integration und CI ausstehend

## 1. Projektziel und Umfang

Die **bestehende Kalenderentität** erhält **optionale, benutzerspezifische Filter**. Es sollen keine weiteren Kalenderentitäten angelegt und für die Filterfunktion keine zusätzlichen API-Abfragen benötigt werden.

Filter für die über `GET /api/v2/pull/all` bereitgestellten Datensätze in `data.events.items`:

1. **Persönliche Adressierung:** `ucr_self_addressed = true`, `false` oder keine Einschränkung.
2. **Teilnahmestatus, Mehrfachauswahl:** `participation = 0` (ohne Rückmeldung), `1` (zugesagt), `2` (unsicher), `3` (abgesagt).
3. **Antwortmöglichkeit:** `answerable = false` als gesondert behandelbarer Fall („keine Rückmeldung möglich“). Er ist **nicht** mit `participation = 0` gleichzusetzen.

**Abnahmeszenario:** „Nur persönlich adressiert“ und die Teilnahmestatus `0` + `1` auswählen; dadurch werden nicht adressierte und abgesagte Termine ausgeblendet. Filter bleiben opt-in; ohne Aktivierung entspricht die Ausgabe dem bisherigen Kalender.

**Nicht im Scope:** Gruppenfilter anhand `group`, Änderung von DIVERA-Terminen, Erzeugung weiterer Kalender, Änderung der API-Zugriffsrechte, allgemeine Umstrukturierung von `config_entry.options`.

## 2. Verbindliche Vorgaben des Maintainers

Die folgenden Anforderungen stammen aus [Kommentar zu Issue #180](https://github.com/moehrem/DiveraControl/issues/180#issuecomment-7131950035):

- [ ] Änderungen ausschließlich im **eigenen Fork** entwickeln und den PR gegen **`moehrem:dev`**, nicht gegen `main`, richten.
- [ ] Alle Kalenderfilter **optional** gestalten.
- [ ] Einstellungen **pro UCR** in `config_entry.data["user_cluster_relations"]` speichern, **nicht** in `config_entry.options`.
- [ ] **Minor-Version des Config-Entry-Schemas** erhöhen; die im Projekt vorhandene Kopplung an die Manifestversion beachten.
- [ ] **Migration in `custom_components/diveracontrol/__init__.py` / `async_migrate_entry`** implementieren.
- [ ] **`config_flow.py` und `options_flow.py`** an die erweiterte UCR-Struktur anpassen.

Der Maintainer hat keine konkrete Testfallliste vorgeschrieben. Die nachfolgenden Testfälle sind die **technischen Abnahmetests dieses Arbeitsplans**; die CI-Prüfungen in Abschnitt 5 sind bereits im Repository vorhanden.

## 3. Vorgeschlagenes Konfigurationsmodell (vor Implementierung festlegen)

Die vorhandenen Cluster- und UCR-Daten bleiben erhalten; jede UCR erhält zusätzliche Kalenderoptionen. Beispiel ohne echte Zugangsdaten:

```json
{
  "user_cluster_relations": {
    "<ucr_id>": {
      "username": "Beispiel",
      "accesskey": "<bereits vorhanden>",
      "calendar_filter": {
        "addressed": "all",
        "participation_enabled": false,
        "participation": [0, 1, 2, 3],
        "include_not_answerable": true
      }
    }
  }
}
```

**Vorgesehene Semantik:**

- `addressed`: `all` (Standard), `true`, `false`. Es ist eine Auswahl mit drei Möglichkeiten, keine zwei widersprüchlichen Checkboxen.
- `participation_enabled = false`: keine Einschränkung nach Antwortstatus; die übrigen Teilnahmeoptionen haben dann keine Wirkung.
- `participation_enabled = true`: Bei `answerable = true` wird nur aufgenommen, wenn `participation` in der ausgewählten Liste enthalten ist.
- Bei `answerable = false` greift unabhängig vom numerischen Teilnahmecode `include_not_answerable`.
- Filter für persönliche Adressierung und Antwortstatus werden **UND-verknüpft**.
- Fehlende oder unbekannte API-Felder: Ohne aktivierten Filter bleibt der Termin sichtbar. Bei aktiver Adressierungsprüfung werden nur explizite boolesche Werte akzeptiert. Bei aktivem Teilnahmestatusfilter werden unbekannte Antwortmöglichkeiten bzw. unbekannte oder nicht ganzzahlige Statuswerte ausgeschlossen. `answerable = false` wird unabhängig vom Status über `include_not_answerable` ausgewertet. Ausschlussgründe werden auf DEBUG-Ebene ohne Termininhalte protokolliert.
- Konfiguration: Fehlende oder ungültige Einstellungen werden durch Standardwerte ersetzt. Gültige Statuscodes aus UI-Auswahlen (`"0"` bis `"3"`) werden in Ganzzahlen umgewandelt; Duplikate werden entfernt und eine bewusst leere Liste bleibt leer.
- `participation = 2` wurde im persönlichen API-Test noch **nicht** verifiziert; deshalb vorerst nicht als empirisch bestätigt kennzeichnen.

> Der Filtervertrag ist in `calendar_filters.py` und der Schlüssel `D_CALENDAR_FILTER` in `const.py` implementiert. Die Speicherung, Migration und Nutzung in der Kalenderentität erfolgen erst in den folgenden Arbeitspaketen.

## 4. Arbeitspakete

### AP-00 · Ausgangsbasis prüfen — erledigt
**Dateien:** keine

- [x] Fork `Bhomas86/DiveraControl` vorhanden.
- [x] `dev` des Forks mit `moehrem:dev` abgeglichen (zum Einrichtungszeitpunkt identisch).
- [x] Arbeitsbranch `feature/calendar-filters` aus `dev` angelegt.
- [x] Vor dem ersten Implementierungscommit erneut auf Änderungen in Upstream-`dev` prüfen. Abgleich am 06.12.2026: 0 Commits hinter Upstream.

**Ergebnis:** Isolierte Entwicklungsbasis, Änderungen am Original ausgeschlossen.

### AP-01 · Datenmodell und Filtervertrag festlegen — erledigt
**Dateien:** `const.py`, `calendar_filters.py`, `tests/test_calendar_filters.py`

- [x] Schlüssel, Werte und Standardkonfiguration für `calendar_filter` festlegen.
- [x] Auswahl „alle / nur adressierte / nur nicht adressierte“ sowie die Mehrfachauswahl `0,1,2,3` spezifizieren.
- [x] Verhalten von `answerable = false`, unbekannten Statuswerten und fehlenden Feldern dokumentieren.
- [x] Eine zentrale Funktion zur Normalisierung/Validierung der Einstellungen vorsehen.
- [x] Für sämtliche vorhandenen UCRs rückwärtskompatible Standardwerte definieren.

**Akzeptanz:** Alle Filterkombinationen besitzen eine eindeutige und dokumentierte Bedeutung.

**Implementierung:** `normalize_calendar_filter()` erzeugt kanonische, voneinander unabhängige Einstellungen; `should_include_event()` prüft beide Filterdimensionen. 45 isolierte Unit-Tests unter Python 3.13 erfolgreich (06.12.2026). Die getesteten Quelldateien wurden anhand ihrer Git-Blob-SHAs mit dem Arbeitsbranch abgeglichen. Die vollständige Home-Assistant-Testsuite und Python-3.14-CI bleiben offen.

### AP-02 · Config-Entry-Migration und Schema-Version — implementiert
**Dateien:** `__init__.py`, `manifest.json`, `calendar_filters.py`, `tests/test_init.py`

- [x] Vorhandene `async_migrate_entry`-Migrationskette analysieren; keine alte Migration übergehen.
- [x] Minor-Version entsprechend der Projektkonvention erhöhen; Manifest-/ConfigFlow-Version konsistent halten.
- [x] Migrationsschritt für vorhandene `user_cluster_relations` implementieren.
- [x] Für jede UCR fehlende Filterwerte ergänzen; bestehende `username`, `accesskey` und unbekannte Zusatzfelder beibehalten.
- [x] Migration **idempotent** durchführen: bestehende Filtereinstellungen nicht überschreiben.
- [x] Keine ungewollte Änderung an Cluster-IDs, UCR-IDs oder Entitäts-IDs.

**Akzeptanz:** Alte Konfigurationen werden ohne Datenverlust übernommen und zeigen standardmäßig dieselben Termine wie vorher.

**Implementierung:** Manifestversion `2.3.0` (Config-Entry-Version `2`, Minor-Version `3` aus `const.py` / ConfigFlow). `async_migrate_entry()` führt `_migrate_to_v2_3_0()` nach dem bisherigen 2.0-Migrationsschritt aus. Neue Filterfelder werden mittels `with_calendar_filter_defaults()` pro UCR ergänzt; vorhandene gültige Filterwerte, unbekannte Zusatzfelder, Zugangsdaten und UCR-Schlüssel bleiben erhalten. Nicht als Mapping gespeicherte Filterdaten erhalten Standardwerte; fehlerhafte UCR-Einträge bzw. Relations-Strukturen werden nicht gelöscht. Die bisherige Anpassung der Config-Entry-Unique-ID und Bereinigung der Entity Registry bleiben auf den historischen 1.x→2.0-Pfad begrenzt. Die 2.x→2.3-Migration benötigt keine DIVERA-API-Abfrage.

**Tests (06.12.2026):** 13/13 isolierte pytest-Tests unter Python 3.13 erfolgreich. Die getestete Filterdatei stimmt mit dem Git-Blob überein; der getestete Ausschnitt von `__init__.py` (neuer Migrationshelfer und `async_migrate_entry()`) wurde anhand einer Prüfsumme mit GitHub abgeglichen. Die lokale Testumgebung verwendet simulierte Home-Assistant-Config-Entries; ältere Migrationshelfer sind für die Prüfung der Aufrufkette gemockt. Zusätzliche HA-Tests wurden in `tests/test_init.py` ergänzt (Upgrades von 2.0/2.1/2.2, mehrere UCRs, Idempotenz, fehlerhafte Relationsdaten); die vorhandenen 1.x-Upgradetests prüfen nun auch die Filterdefaults. Diese HA-Tests und die vollständige Python-3.14-CI sind noch nicht ausgeführt. Die Neuanlage von Config-Entries mit persistierten Filterdefaults wurde anschließend in AP-03 umgesetzt. Keine Freigabe zur produktiven Installation.

### AP-03 · Erstanlage und Erweiterung vorhandener Benutzer — implementiert
**Dateien:** `config_flow.py`, `tests/test_config_flow_calendar_filters.py`

- [x] Neue Cluster und UCRs mit rückwärtskompatiblen Filter-Standardwerten anlegen.
- [x] Beim Hinzufügen weiterer UCRs zum bestehenden Cluster vorhandene Filterdaten unverändert lassen.
- [x] Normierung von UCR-Schlüsseln (Strings) berücksichtigen.
- [x] Keine zusätzlichen DIVERA-API-Abfragen für die Filter einführen.

**Akzeptanz:** Neue und nachträglich hinzugefügte UCRs sind unabhängig konfigurierbar; bestehende UCRs bleiben unverändert.

**Implementierung:** `_upsert_cluster()` ergänzt bei neuen UCRs über `with_calendar_filter_defaults()` die Filterstandardwerte und normalisiert neue UCR-Schlüssel auf Strings. Sowohl die Neuanlage über `_create_cluster()` als auch der Merge in bestehende Cluster nutzen diesen Pfad. Bestehende UCR-Datensätze bleiben unverändert, auch bei numerischen oder als String gelieferten IDs. `_handle_duplicates()` nutzt den normalisierten ID-Vergleich schon vor der Cluster-Auswahl. Ein Merge ohne neue UCRs löst keinen Update/Reload aus. Ungültige gespeicherte Relations-Strukturen werden beim Merge nicht überschrieben; eine Neuanlage ohne gültige UCRs wird abgebrochen. Keine zusätzliche API-Abfrage, keine Änderung an `config_entry.options`, keine Änderungen an API-Client oder Schema erforderlich.

**Tests (06.12.2026):** 10/10 isolierte pytest-Tests unter Python 3.13.5 erfolgreich (0,05 s). Die relevanten Methodenausschnitte von `config_flow.py` und die verwendeten Default-Helfer wurden unverändert aus GitHub übernommen und per FNV-1a-Prüfsumme abgeglichen (`3b1fc914`, `26a0cde5`). Home-Assistant-Objekte, Persistierung und Reload wurden simuliert. Zehn entsprechende Testfälle für die echte Home-Assistant-Umgebung sind in `tests/test_config_flow_calendar_filters.py` ergänzt; diese wurden hier mangels HA-Abhängigkeiten und Python 3.14 nicht ausgeführt. Vollständige HA-/CI-Validierung steht weiterhin aus.

### AP-04 · Home-Assistant-Options-Flow pro UCR
**Dateien:** `options_flow.py`, `schemas.py`, `translations/de.json`, `translations/en.json`

- [ ] In der bestehenden Benutzer-Auswahl den passenden UCR-Kontext beibehalten.
- [ ] Einen Schritt „Kalenderfilter“ für den ausgewählten Benutzer ergänzen.
- [ ] Adressierungsmodus als Auswahlfeld und Teilnahmestatus als echte Mehrfachauswahl/Checkboxen bereitstellen.
- [ ] „Keine Antwort möglich“ separat konfigurieren; bei deaktiviertem Statusfilter bleibt dieser Wert ohne Filterwirkung.
- [ ] Gespeicherte Werte beim erneuten Öffnen korrekt vorbelegen.
- [ ] Änderungen nur unter `config_entry.data["user_cluster_relations"][ucr_id]` persistieren.
- [ ] Nur die ausgewählte UCR ersetzen; andere UCRs sowie API-Keys erhalten.
- [ ] Bestehenden Reload-/Update-Ablauf der Integration nutzen.
- [ ] Übersetzungen und Home-Assistant-Formularvalidierung ergänzen.

**Akzeptanz:** Die Einstellungen lassen sich im UI speichern, wieder öffnen und für verschiedene UCRs separat ändern.

### AP-05 · Filter in der vorhandenen Kalenderentität
**Dateien:** `calendar_entity.py`, ggf. `coordinator.py` nur zum **Lesen** bestehender UCR-Daten

- [ ] Filterkonfiguration der aktuellen `coordinator.ucr_id` lesen.
- [ ] Vor dem Anfügen in `update_events()` die zentrale Filterfunktion anwenden.
- [ ] `event` (nächster Termin) und `async_get_events()` müssen dieselben gefilterten Daten verwenden.
- [ ] Änderungen nach Coordinator-Refresh bzw. Options-Reload übernehmen.
- [ ] Termin-ID, Zeit, Beschreibung und Ort nicht unnötig verändern.
- [ ] Keine neue Kalenderentität erstellen, keine zusätzlichen API-Aufrufe.

**Akzeptanz:** Ausgewählte Filter gelten konsistent für Kalenderansicht und Automationen; ohne Filter bleibt das frühere Verhalten erhalten.

### AP-06 · Kalender- und API-Daten-Tests
**Dateien:** `tests/test_calendar.py`, `tests/test_calendar_filters.py`, anonymisierte Fixtures

**Zwischenstand:** Die isolierte Filterlogik ist bereits mit 45 Tests geprüft (AP-01). Die Integrationstests der Kalenderentität und die Ausführung im vollständigen Home-Assistant-Testsystem sind weiterhin offen.

- [ ] Standardmodus ohne Filter übernimmt alle bisherigen gültigen Termine.
- [ ] Adressierungsmodi `all`, `true` und `false` einzeln testen.
- [ ] Statuswerte `0`, `1`, `2`, `3` einzeln testen.
- [ ] Kombination `0 + 1` zeigt unbestätigte und zugesagte Termine; `3` wird ausgeblendet.
- [ ] `answerable = false` separat testen, insbesondere wenn `participation = 0`.
- [ ] AND-Kombination aus Adressierung und Statusfilter prüfen.
- [ ] Keine Antwortmöglichkeit + nicht adressiert wird durch aktivierten persönlichen Hauptfilter ausgeschlossen.
- [ ] Fehlende/unerwartete Statusfelder und unbekannte Statuswerte prüfen.
- [ ] Mehrere gleichzeitige Termine und Terminüberschneidungen prüfen.
- [ ] `event`, `async_get_events()` und Updates zeigen dasselbe Filterverhalten.
- [ ] Bestehende `tests/test_calendar.py` bleiben erfolgreich.

**Bekannte anonymisierte Referenzfälle (ohne Betreff/Inhalt):**

| Fall | `ucr_self_addressed` | `answerable` | `participation` | Erwartung bei persönlichem Filter + Status `0,1` |
|---|---|---|---|---|
| A | `true` | `true` | `0` | anzeigen |
| B | `true` | `true` | `1` | anzeigen |
| C | `true` | `true` | `3` | ausblenden |
| D | `false` | `false` | `0` | ausblenden |

Die Referenzfälle sind durch lokale API-Auswertung bestätigt; keine personenbezogenen Daten oder API-Schlüssel in Tests/Commits aufnehmen.

### AP-07 · Config-Flow-, Options-Flow- und Migrationstests
**Dateien:** `tests/test_init.py`, weitere neue/erweiterte Tests unter `tests/`

**Zwischenstand:** Migrationstests für die bestehenden Versionen 2.0/2.1/2.2, mehrere UCRs, wiederholte Migration und den alten Upgrade-Pfad sind im Repository ergänzt. 13 isolierte Migrationstests mit Mock-Umgebung bestanden. In AP-03 wurden zusätzlich 10 isolierte Config-Flow-Tests bestanden und entsprechende HA-Testfälle ergänzt. Die Options-Flow-Tests und die Ausführung der vollständigen HA-Tests bleiben offen.

- [ ] Migration von bestehender Konfiguration ohne `calendar_filter` (eine UCR).
- [ ] Migration mit mehreren UCRs und unterschiedlichen bestehenden Zusatzdaten.
- [ ] Wiederholte Migration erhält bereits gesetzte Filterwerte (Idempotenz).
- [ ] Historischer Upgrade-Pfad über vorhandene ältere Schema-Versionen wird nicht beschädigt.
- [ ] Neuer Config-Flow setzt korrekte Standardwerte.
- [ ] Weitere UCR ergänzen: bestehende Filter/Accesskeys bleiben erhalten.
- [ ] Options-Flow speichert Auswahl für UCR A; UCR B bleibt unverändert.
- [ ] Wiederöffnen des Options-Flows lädt gespeicherte Einstellungen.
- [ ] Ungültige Eingaben werden abgefangen; Filterkonfiguration beschädigt nicht den Cluster.
- [ ] Reload aktualisiert das Kalenderergebnis, ohne Duplikate oder neue Entitäts-IDs.

**Akzeptanz:** Rückwärtskompatibilität, Datenintegrität und UCR-Isolation sind automatisiert nachgewiesen.

### AP-08 · Dokumentation, Repository-CI und Pull Request
**Dateien:** `README.md`, `README.en.md` sofern passend; PR-Beschreibung

- [ ] Bedienung, Default-Verhalten und Beispiele dokumentieren.
- [ ] Keine geheimen Zugangsdaten oder realen Teilnehmer-/Termininhalte einchecken.
- [ ] Formatierung, Linting, Typprüfung und gesamte Testsuite erfolgreich ausführen.
- [ ] GitHub Actions `HomeAssistant Tests` und `HomeAssistant CI` beim PR prüfen.
- [ ] PR nur von `Bhomas86:feature/calendar-filters` nach `moehrem:dev` erstellen.
- [ ] Auf Issue [#180](https://github.com/moehrem/DiveraControl/issues/180) verweisen, Migration und neue Optionen nachvollziehbar erläutern.
- [ ] Feedback des Maintainers bearbeiten; erst nach grünem CI und Review als abgeschlossen markieren.

**Akzeptanz:** Reproduzierbar getesteter PR, vollständige Dokumentation und keine Regressionen.

## 5. Vorhandene Test- und Qualitätsprüfungen im Repository

Die folgenden Befehle bzw. Prüfer entsprechen den bestehenden Workflows [`homeassistant_tests.yml`](https://github.com/moehrem/DiveraControl/blob/dev/.github/workflows/homeassistant_tests.yml) und [`homeassistant_ci.yml`](https://github.com/moehrem/DiveraControl/blob/dev/.github/workflows/homeassistant_ci.yml). Sie sind **Repository-CI-Vorgaben**, nicht eine vom Maintainer einzeln aufgezählte Testliste.

**Umgebung:** In GitHub Actions: Python **3.14**, Abhängigkeiten über `requirements.txt`.

```bash
python -m pip install -r requirements.txt
pytest tests/ --cov=custom_components.diveracontrol --cov-report=xml --cov-report=term-missing
black . --check --diff --line-length=88
ruff check custom_components/diveracontrol
pylint custom_components/diveracontrol --rcfile=.pylintrc
mypy custom_components/diveracontrol
```

**Zusätzliche CI-Jobs:** Home Assistant **hassfest** sowie **HACS Validation** (über GitHub Actions). Die Lint- und Validierungsjobs laufen im bestehenden Repository bei Pull Requests gegen `dev`/`main`; ein Push auf einen separaten Feature-Branch löst sie gemäß gegenwärtiger Workflowdefinition nicht automatisch aus.

**Vor PR verpflichtend prüfen:**

- [ ] Vollständige pytest-Suite grün.
- [ ] Black, Ruff, Pylint und MyPy grün.
- [ ] hassfest und HACS Validation grün.
- [ ] Keine unbeabsichtigten Änderungen an `main`, API-Schlüsseln, UCR-IDs oder dem bisherigen Kalenderverhalten.

## 6. Reihenfolge, Status und Fertigstellung

**Abhängigkeiten:** AP-01 → AP-02 / AP-03 → AP-04 / AP-05 → AP-06 / AP-07 → AP-08. AP-00 und AP-01 sind abgeschlossen; AP-02 und AP-03 sind implementiert und isoliert getestet. AP-06 und AP-07 wurden begonnen; AP-04, AP-05 und AP-08 sind offen. Die vollständige HA-/CI-Validierung steht weiterhin aus.

| Paket | Inhalt | Status |
|---|---|---|
| AP-00 | Fork und Arbeitsbranch | Erledigt; Upstream-Abgleich am 06.12.2026 |
| AP-01 | Filtermodell und Semantik | Erledigt (45 isolierte Unit-Tests erfolgreich) |
| AP-02 | Config-Entry-Migration & Version | Implementiert; 13 isolierte Tests erfolgreich, HA-Tests offen |
| AP-03 | Config-Flow / Anlage neuer UCRs | Implementiert; 10 isolierte Tests erfolgreich, HA-Tests offen |
| AP-04 | Options-Flow / UI | Offen |
| AP-05 | Kalenderfilter | Offen |
| AP-06 | Kalender- und Status-Tests | Begonnen; Entitäts- und HA-Integrationstests offen |
| AP-07 | Konfigurations- und Migrationstests | Begonnen; Migration/Config-Flow isoliert getestet, Options-Flow und HA-Ausführung offen |
| AP-08 | Dokumentation, CI, Pull Request | Offen |

**Definition of Done:** Optionale Filter pro UCR, sichere Migration, unveränderte Standarddarstellung, vollständig dokumentierte und bestandene Tests/Checks, Pull Request gegen Upstream-`dev`.