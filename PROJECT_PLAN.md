# Projektplan: Optionale DIVERA-Kalenderfilter

**Repository:** [Bhomas86/DiveraControl](https://github.com/Bhomas86/DiveraControl)  
**Arbeitsbranch:** `feature/calendar-filters` (Basis: `dev`)  
**Ziel für Pull Request:** [moehrem/DiveraControl](https://github.com/moehrem/DiveraControl), Branch `dev`  
**Feature Request:** [moehrem/DiveraControl#180](https://github.com/moehrem/DiveraControl/issues/180)  
**Stand:** 07.12.2026 · AP-00 bis AP-07 abgeschlossen; alle automatisierten Prüfungen und 12/12 manuelle Abnahmetests bestanden; AP-08: Upstream-PR und Maintainer-Review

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

- [ ] Änderungen ausschließlich im **eigenen Fork** entwickeln und den PR gegen **`moehrem:dev`**, nicht gegen `main`, richten. Entwicklung abgeschlossen; PR-Erstellung steht an.
- [x] Alle Kalenderfilter **optional** gestalten.
- [x] Einstellungen **pro UCR** in `config_entry.data["user_cluster_relations"]` speichern, **nicht** in `config_entry.options`.
- [x] **Minor-Version des Config-Entry-Schemas** erhöhen; die im Projekt vorhandene Kopplung an die Manifestversion beachten.
- [x] **Migration in `custom_components/diveracontrol/__init__.py` / `async_migrate_entry`** implementieren.
- [x] **`config_flow.py` und `options_flow.py`** an die erweiterte UCR-Struktur anpassen.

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

> Der Filtervertrag ist in `calendar_filters.py` implementiert; Speicherung pro UCR, Migration, Config-/Options-Flow und Anwendung in der bestehenden Kalenderentität sind umgesetzt. Die vollständige HA-Pytest-Suite ist bestanden; statische Qualitätsprüfungen und der manuelle HA-Praxistest stehen noch aus.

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

### AP-04 · Home-Assistant-Options-Flow pro UCR — implementiert
**Dateien:** `options_flow.py`, `schemas.py`, `translations/de.json`, `translations/en.json`

- [x] In der bestehenden Benutzer-Auswahl den passenden UCR-Kontext beibehalten.
- [x] Einen Schritt „Kalenderfilter“ für den ausgewählten Benutzer ergänzen.
- [x] Adressierungsmodus als Auswahlfeld und Teilnahmestatus als echte Mehrfachauswahl/Checkboxen bereitstellen.
- [x] „Keine Antwort möglich“ separat konfigurieren; bei deaktiviertem Statusfilter bleibt dieser Wert ohne Filterwirkung.
- [x] Gespeicherte Werte beim erneuten Öffnen korrekt vorbelegen.
- [x] Änderungen nur unter `config_entry.data["user_cluster_relations"][ucr_id]` persistieren.
- [x] Nur die ausgewählte UCR ersetzen; andere UCRs sowie API-Keys erhalten.
- [x] Bestehenden Reload-/Update-Ablauf der Integration nutzen.
- [x] Übersetzungen und Home-Assistant-Formularvalidierung ergänzen.

**Akzeptanz:** Die Einstellungen lassen sich im UI speichern, wieder öffnen und für verschiedene UCRs separat ändern.

**Implementierung:** Separater Menüpunkt „Kalenderfilter“, Wiederverwendung des bestehenden UCR-Auswahlformulars, ein Adressierungs-Selector, Mehrfachauswahl des Teilnahmestatus, Aktivierung und Option für Termine ohne Antwortmöglichkeit. Validierte Selektorwerte werden als kanonische Integer-Status gespeichert. Nur die ausgewählte UCR wird aktualisiert; vorhandene weitere Daten, andere Benutzer und vorhandene `config_entry.options` werden erhalten. Reload nur bei geänderten Filtern. Deutsche und englische Übersetzungen vorhanden. UI-Praxistest und echte HA-Tests offen.

### AP-05 · Filter in der vorhandenen Kalenderentität — implementiert
**Dateien:** `calendar_entity.py`, ggf. `coordinator.py` nur zum **Lesen** bestehender UCR-Daten

- [x] Filterkonfiguration der aktuellen `coordinator.ucr_id` lesen.
- [x] Vor dem Anfügen in `update_events()` die zentrale Filterfunktion anwenden.
- [x] `event` (nächster Termin) und `async_get_events()` müssen dieselben gefilterten Daten verwenden.
- [x] Änderungen nach Coordinator-Refresh bzw. Options-Reload übernehmen.
- [x] Termin-ID, Zeit, Beschreibung und Ort nicht unnötig verändern.
- [x] Keine neue Kalenderentität erstellen, keine zusätzlichen API-Aufrufe.

**Akzeptanz:** Ausgewählte Filter gelten konsistent für Kalenderansicht und Automationen; ohne Filter bleibt das frühere Verhalten erhalten.

**Implementierung:** Die Kalenderentität lädt ihre UCR-Konfiguration bei der Verarbeitung von Terminen und nutzt `should_include_event()` für den bestehenden Terminbestand. Die beim Setup bereits geladenen Coordinator-Daten werden sofort verarbeitet. Der nächste Termin und die Zeitraumabfrage nutzen dieselbe gefilterte Liste. Keine zusätzlichen API-Aufrufe oder neuen Entitäten.

### AP-06 · Kalender- und API-Daten-Tests — automatisiert bestanden
**Dateien:** `tests/test_calendar.py`, `tests/test_calendar_filters.py`, anonymisierte Fixtures

**Zwischenstand (06.12.2026):** 53/53 pytest-Tests unter Python 3.13.5 bestanden: 45 Filter-Unit-Tests und 8 Kalenderentitäts-Tests. Quell- und Testdateien mit Git-Blob-SHAs abgeglichen. Der isolierte Lauf verwendet simulierte HA-Klassen, Coordinator und Datumsfunktionen; die echte HA-Testumgebung und Python 3.14 fehlen. Die vollständige HA-Suite ist nicht als bestanden zu werten.

- [x] Standardmodus ohne Filter übernimmt alle bisherigen gültigen Termine.
- [x] Adressierungsmodi `all`, `true` und `false` einzeln testen.
- [x] Statuswerte `0`, `1`, `2`, `3` einzeln testen.
- [x] Kombination `0 + 1` zeigt unbestätigte und zugesagte Termine; `3` wird ausgeblendet.
- [x] `answerable = false` separat testen, insbesondere wenn `participation = 0`.
- [x] AND-Kombination aus Adressierung und Statusfilter prüfen.
- [x] Keine Antwortmöglichkeit + nicht adressiert wird durch aktivierten persönlichen Hauptfilter ausgeschlossen.
- [x] Fehlende/unerwartete Statusfelder und unbekannte Statuswerte prüfen.
- [x] Mehrere gleichzeitige Termine und Terminüberschneidungen prüfen.
- [x] `event`, `async_get_events()` und Updates zeigen dasselbe Filterverhalten.
- [x] Bestehende `tests/test_calendar.py` bleiben erfolgreich.

**Bekannte anonymisierte Referenzfälle (ohne Betreff/Inhalt):**

| Fall | `ucr_self_addressed` | `answerable` | `participation` | Erwartung bei persönlichem Filter + Status `0,1` |
|---|---|---|---|---|
| A | `true` | `true` | `0` | anzeigen |
| B | `true` | `true` | `1` | anzeigen |
| C | `true` | `true` | `3` | ausblenden |
| D | `false` | `false` | `0` | ausblenden |

Die Referenzfälle sind durch lokale API-Auswertung bestätigt; keine personenbezogenen Daten oder API-Schlüssel in Tests/Commits aufnehmen.

- [x] Vollständige Wiederholung in der HA-Testumgebung: 377/377 Tests bestanden (siehe AP-08).
- [x] Manuelle Abnahme am realen DIVERA-Kalender (AP-08): 12/12 bestanden.

### AP-07 · Config-Flow-, Options-Flow- und Migrationstests — automatisiert bestanden
**Dateien:** `tests/test_init.py`, weitere neue/erweiterte Tests unter `tests/`

**Zwischenstand:** Die Migrationstests und Config-Flow-Tests aus AP-02/AP-03 sind vorhanden. In `tests/test_options_flow_calendar_filters.py` sind 7 zusätzliche Tests für Menü, Speichern, UCR-Isolation, Vorbelegung, unveränderte Konfiguration, ungültige Auswahl und leere Mehrfachauswahl ergänzt. Der Reload-/Entitätsfall ist in `tests/test_calendar.py` isoliert geprüft. Die neuen Options-Flow-Tests und die gesamte HA-Testsuite müssen unter der echten HA-Umgebung ausgeführt werden.

- [x] Migration von bestehender Konfiguration ohne `calendar_filter` (eine UCR).
- [x] Migration mit mehreren UCRs und unterschiedlichen bestehenden Zusatzdaten.
- [x] Wiederholte Migration erhält bereits gesetzte Filterwerte (Idempotenz).
- [x] Historischer Upgrade-Pfad über vorhandene ältere Schema-Versionen wird nicht beschädigt.
- [x] Neuer Config-Flow setzt korrekte Standardwerte.
- [x] Weitere UCR ergänzen: bestehende Filter/Accesskeys bleiben erhalten.
- [x] Options-Flow speichert Auswahl für UCR A; UCR B bleibt unverändert.
- [x] Wiederöffnen des Options-Flows lädt gespeicherte Einstellungen.
- [x] Ungültige Eingaben werden abgefangen; Filterkonfiguration beschädigt nicht den Cluster.
- [x] Reload aktualisiert das Kalenderergebnis, ohne Duplikate oder neue Entitäts-IDs.

**Akzeptanz:** Rückwärtskompatibilität, Datenintegrität und UCR-Isolation sind automatisiert nachgewiesen.

- [x] Alle Config-/Options-Flow- und Migrationstests in der vollständigen HA-Testsuite ausgeführt und bestanden (siehe AP-08).

### AP-08 · Dokumentation, Repository-CI und Pull Request — begonnen
**Dateien:** `README.md`, `README.en.md` sofern passend; PR-Beschreibung

- [x] Bedienung, Default-Verhalten und Beispiele in `README.md` und `README.en.md` dokumentieren.
- [x] Neue Testdaten verwenden ausschließlich synthetische Zugangsdaten und Termininhalte.
- [x] Formatierung, Linting, Typprüfung und gesamte Testsuite erfolgreich ausgeführt (CI #6, Tests #8).
- [x] GitHub Actions `HomeAssistant Tests` und `HomeAssistant CI` beim internen Draft-PR geprüft; beide erfolgreich.
- [ ] PR von einem aus `feature/calendar-filters` abgeleiteten Beitragsbranch `contrib/calendar-filters` nach `moehrem:dev` erstellen. Die interne Projektdatei bleibt im Arbeitsbranch; der Upstream-Diff enthält nur Integration, Tests und Benutzerdokumentation.
- [ ] Auf Issue [#180](https://github.com/moehrem/DiveraControl/issues/180) verweisen, Migration und neue Optionen nachvollziehbar erläutern.
- [ ] Feedback des Maintainers bearbeiten; erst nach grünem CI und Review als abgeschlossen markieren.

**Akzeptanz:** Reproduzierbar getesteter PR, vollständige Dokumentation und keine Regressionen.

**CI:** Interner [Draft-PR #1 im eigenen Fork](https://github.com/Bhomas86/DiveraControl/pull/1) gegen dessen `dev` dient ausschließlich der Testausführung. Nicht mergen und nicht mit dem späteren Upstream-PR verwechseln. GitHub Actions wurden am 06.12.2026 durch den Repository-Inhaber aktiviert. Der Workflow [HomeAssistant Tests #1](https://github.com/Bhomas86/DiveraControl/actions/runs/47699231616) ist für Commit `40c4b4dfa643274ac6ef15c69b2ae2ca3bf97c08` erfolgreich abgeschlossen. Ergebnis: 377 Tests bestanden, keine Fehler, Python 3.14.10, 10,27 s pytest-Laufzeit, 76 % Gesamt-Codeabdeckung. `calendar_filters.py`: 100 %, `calendar_entity.py`: 95 %, `__init__.py`: 88 %, `config_flow.py`: 63 %, `options_flow.py`: 62 %, `schemas.py`: 76 %. Codecov-Upload übersprungen (Workflow-Bedingung für Forks); dies beeinträchtigt den Testlauf nicht. Der zweite Workflow `HomeAssistant CI` wurde am 06.12.2026 durch den Repository-Inhaber ebenfalls aktiviert. Die erneute Ausführung wird über diesen Dokumentationscommit angestoßen; statische Qualitätsprüfungen und hassfest/HACS-Validierung bleiben bis zur Auswertung offen. Der nachfolgende reine Dokumentationscommit `2f960e136bdc1c43ef5c630af012bd271181127e` hat die Pytest-Suite ebenfalls bestanden ([Workflow #2](https://github.com/Bhomas86/DiveraControl/actions/runs/47699959429)). Der Beitrag an moehrem bleibt bis zur erfolgreichen Validierung und dem Praxistest offen.

**CI-Ergebnis (06.12.2026):** [HomeAssistant Tests #3](https://github.com/Bhomas86/DiveraControl/actions/runs/47702898751) bestanden; [HomeAssistant CI #1](https://github.com/Bhomas86/DiveraControl/actions/runs/47702898723) fehlgeschlagen. hassfest bestanden. Black meldete vier Formatierungsabweichungen, die entsprechend dem CI-Diff korrigiert wurden (bis Commit `b1fcf6f`); Ruff, Pylint und MyPy wurden im ersten Lauf übersprungen. HACS meldete ausschließlich fehlende Repository-Topics und deaktivierte Issues im Fork; Manifestprüfung bestanden. Repository-Einstellungen müssen durch den Inhaber angepasst werden. Keine Abschwächung der CI-Regeln. Erneute CI ausstehend.

**CI-Folgelauf #4:** [HomeAssistant CI](https://github.com/Bhomas86/DiveraControl/actions/runs/47703280545): Black, Ruff, Pylint (10.00/10) und hassfest bestanden. MyPy meldete eine fehlende Typannotation für `relation` in `calendar_entity.py`; diese wurde in Commit `7c78ddd` ergänzt, ohne Änderung der Laufzeitlogik. [HomeAssistant Tests #6](https://github.com/Bhomas86/DiveraControl/actions/runs/47703280459) bestanden. Die HACS-Metadatenfehler stammten noch aus dem Lauf vor der Änderung der Repository-Einstellungen; der Inhaber meldet Topics und Issues inzwischen eingerichtet. Erneute Prüfung beider Workflows ausstehend.

**Abschließende automatisierte Validierung (06.12.2026):** Commit `5b2c87bde0acf6a463123997006611e7503dda15`: [HomeAssistant Tests #8](https://github.com/Bhomas86/DiveraControl/actions/runs/47703986549) und [HomeAssistant CI #6](https://github.com/Bhomas86/DiveraControl/actions/runs/47703986412) vollständig erfolgreich. Pytest: 377/377, 11,69 s, Gesamtdeckung 76 %, Filterlogik 100 %, Kalenderentität 95 %. Black: 56 Dateien unverändert; Ruff: bestanden; Pylint: 10,00/10; MyPy: 29 Quelldateien ohne Fehler; hassfest: bestanden; HACS: 10/10 Prüfungen bestanden. Nicht blockierende Warnungen: Node.js-20-basierte vorhandene GitHub-Actions und fehlende Manifest-Kategorien. Keine CI-Regeln abgeschwächt. Freigabe ausschließlich zum Praxistest auf einer isolierten HA-Testinstanz, noch nicht für die produktive Installation oder den Upstream-PR.

**Manuelle Abnahme (isolierte HA-Testinstanz, erst nach CI):**

**Erster Praxistest:** Der Betreiber hat die bestehende Integration von 2.2.0 auf 2.3.0 aktualisiert und Schema 2 / Minor 3 mit einer UCR bestätigt. Die standardmäßige Adressierung `all` war vorhanden; die Änderung über die Oberfläche auf `true` wurde gespeichert und bewirkte einen sichtbaren Unterschied im Kalender. Die Teilnahmefilter waren noch deaktiviert, alle vier Status ausgewählt und Termine ohne Antwortmöglichkeit zugelassen. Keine Zugangsdaten oder Termininhalte übermittelt. Weitere manuelle Tests (insbesondere Teilnahmestatus, Wiederherstellung und Protokollprüfung) stehen aus.

- [x] Migration auf Schema 2.3 und Übernahme der UCR bestätigt.
- [x] Standardwert `all`, Speichern von `true` und sichtbare Filterwirkung bestätigt.
- [x] Bestehenden Config-Entry von Version 2.2.0 aktualisieren; Standardkonfiguration übernommen und Kalender ohne Filter unverändert.
- [x] Optionen → Kalenderfilter öffnen; Adressierungsmodi und Mehrfachauswahl geprüft.
- [x] Teilnahmestatus einzeln und kombiniert, leere Auswahl sowie Termine ohne Antwortmöglichkeit geprüft.
- [x] Filter speichern, Neustart und Persistierung geprüft.
- [x] Filter deaktivieren und bisherige Kalenderliste wiederherstellen.
- [x] HA-Protokoll: laut Betreiber und Screenshot keine neuen Probleme.
- Weitere UCRs und unveränderte Entitäts-IDs sind automatisiert geprüft; im Praxistest war nur eine UCR vorhanden, ein separater Vorher-/Nachher-ID-Abgleich wurde nicht dokumentiert. Status 2 bleibt ohne gesonderten realen Referenzfall; automatisiert getestet.

**Abnahme 07.12.2026:** Alle zwölf vom Betreiber ausgeführten Tests bestanden. Keine realen Termininhalte, Zugangsdaten oder privaten Infrastrukturangaben werden im Upstream-PR veröffentlicht. Der getestete Programmstand `5b2c87bde0acf6a463123997006611e7503dda15` unterscheidet sich vom aktuellen Arbeitsbranch `92ef4eaf789cb48170ab046c77c7098c69836fab` ausschließlich durch diese interne Projektdatei; beide Workflows sind auch auf letzterem Commit grün ([Tests](https://github.com/Bhomas86/DiveraControl/actions/runs/47711759903), [CI](https://github.com/Bhomas86/DiveraControl/actions/runs/47711759915)). Upstream-Abgleich: 0 Commits hinter `moehrem:dev`.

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

- [x] Vollständige pytest-Suite grün (377/377, Workflow #1; siehe AP-08).
- [x] Black, Ruff, Pylint und MyPy grün (CI #6).
- [x] hassfest und HACS Validation grün (CI #6).
- [ ] Keine unbeabsichtigten Änderungen an `main`, API-Schlüsseln, UCR-IDs oder dem bisherigen Kalenderverhalten.

## 6. Reihenfolge, Status und Fertigstellung

**Abhängigkeiten:** AP-01 → AP-02 / AP-03 → AP-04 / AP-05 → AP-06 / AP-07 → AP-08. AP-00 bis AP-07 sind implementiert und die vollständige HA-Pytest-Suite ist bestanden. Dokumentation in AP-08 ist ergänzt. Alle statischen CI-Prüfungen sowie hassfest/HACS sind bestanden. Praxistest bestanden; Upstream-PR und Review stehen aus.

| Paket | Inhalt | Status |
|---|---|---|
| AP-00 | Fork und Arbeitsbranch | Erledigt; Upstream-Abgleich am 06.12.2026 |
| AP-01 | Filtermodell und Semantik | Erledigt (45 isolierte Unit-Tests erfolgreich) |
| AP-02 | Config-Entry-Migration & Version | Implementiert; HA-Tests bestanden |
| AP-03 | Config-Flow / Anlage neuer UCRs | Implementiert; HA-Tests bestanden |
| AP-04 | Options-Flow / UI | Implementiert; HA-Tests und UI-Praxistest bestanden |
| AP-05 | Kalenderfilter | Implementiert; HA-Tests bestanden |
| AP-06 | Kalender- und Status-Tests | Automatisiert und praktisch bestanden |
| AP-07 | Konfigurations- und Migrationstests | Automatisiert bestanden |
| AP-08 | Dokumentation, CI, Pull Request | Alle automatisierten Prüfungen und 12/12 Praxistests bestanden; Upstream-PR und Review offen |

**Definition of Done:** Optionale Filter pro UCR, sichere Migration, unveränderte Standarddarstellung, vollständig dokumentierte und bestandene Tests/Checks, Pull Request gegen Upstream-`dev`.