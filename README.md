<p align="center">
  <a href="https://www.divera247.com">
    <img src="https://help.divera247.com/download/attachments/137068970/DIVERA247-Logo-Horizontal-Red-Black-RGB_1.png?version=1&modificationDate=1781185774529&api=v2" alt="Divera 24/7">
  </a>
</p>


---

[![English](https://img.shields.io/badge/🇬🇧%20-English-blue)](README.en.md)

---

![GitHub Release](https://img.shields.io/github/v/release/moehrem/DiveraControl?sort=semver)
![GitHub last commit](https://img.shields.io/github/last-commit/moehrem/DiveraControl)
![GitHub commit activity](https://img.shields.io/github/commit-activity/m/moehrem/DiveraControl)
![GitHub issues](https://img.shields.io/github/issues/moehrem/DiveraControl)
![HA Analytics](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fanalytics.home-assistant.io%2Fcustom_integrations.json&query=%24.diveracontrol.total&label=Active%20Installations)
[![hacs](https://img.shields.io/badge/HACS-Integration-blue.svg)](https://github.com/hacs/integration)
[![HASS QS](https://github.com/moehrem/DiveraControl/actions/workflows/homeassistant_tests.yml/badge.svg)](https://github.com/moehrem/DiveraControl/actions/workflows/homeassistant_tests.yml)
[![HACS QS](https://github.com/moehrem/DiveraControl/actions/workflows/homeassistant_ci.yml/badge.svg)](https://github.com/moehrem/DiveraControl/actions/workflows/homeassistant_ci.yml)

---

# DiveraControl für Home Assistant

💡 **Fehler oder Funktionswünsche?** Bitte erstelle ein [Issue](https://github.com/moehrem/DiveraControl/issues). Vielen Dank! 👍

---

## 🔍 Was ist DiveraControl?

**DiveraControl** ist eine **Integration von [Divera 24/7](https://www.divera247.com) in [Home Assistant](https://www.home-assistant.io/)**. Sie stellt umfassende Daten von angebundenen Divera-Einheiten bereit und ermöglicht über Aktionen den bidirektionalen Datenaustausch – z. B. zum Ändern von Status oder Auslösen von Alarmen.

Die Integration richtet sich an **Anwender, Administratoren und Einheitenbesitzer**. Abhängig von den individuellen Berechtigungen in Divera stehen verschiedene Funktionen zur Verfügung.

> **Hinweis:** Auf vielfachen Wunsch wurden mit **v2.0.0** auch persönliche Funktionen umgesetzt, sodass die Integration nun auch für den Heimbedarf sinnvoll einsetzbar ist.

Wachen, Fahrzeuge und Geräte werden zunehmend smarter. Die entstehenden Daten lassen sich nutzbringend einsetzen, um Einsätze und Alltag **effektiver und automatisierter zu gestalten**. Leider gibt es kaum erschwingliche Lösungen für die Verwaltung und Steuerung dieser Daten. **Home Assistant** bietet hier eine kostengünstige Zentrale zur Steuerung und Überwachung von:
- Beleuchtung, Türen & Toren,
- Monitoren & Sprachausgaben,
- Fahrzeugpositionen, Besatzungen & Status,
- Gerätepositionen & Akkuständen,
- theoretisch **jeder beliebigen Anwendung**, solange die Daten in Home Assistant verarbeitbar sind.

**DiveraControl** schließt diese Lücke: Es stellt die **Schnittstelle zu Divera** bereit und ermöglicht eine **nahtlose Integration** der Einheit in Home Assistant.

---

## ⚠️ Haftungsausschluss & Datenschutz

Diese Integration ist ein **Community-Projekt ohne Verbindung zur DIVERA GmbH** und wird von dieser **nicht unterstützt**.

> **Wichtig:** Der Betreiber der Home Assistant-Instanz ist **allein verantwortlich** für:
> - **Datenschutzkonformität** (insb. DS-GVO, BDSG, organisatorische Vorgaben)
> - **Sichere Konfiguration** (Zugriffsrechte, Protokollierung, API-Schlüssel)
> - **Fallback-Strategien** für den Produktivbetrieb

**Keine Gewähr** für Verfügbarkeit, Fehlerfreiheit oder Eignung für bestimmte Zwecke.
**Teste die Einrichtung vor dem Produktiveinsatz umfassend!**

---

## ✅ Funktionsumfang

Die Kommunikation mit Divera erfolgt **ausschließlich über die APIv2**.

---

### 📥 Datenabfrage und -bereitstellung

| **Daten**                     | **Beschreibung**                          |
|-------------------------------|------------------------------------------|
| Alarmdaten                    | Alle nicht archivierten Alarme          |
| Letzter Alarm                 | Details zum aktuellsten Alarm            |
| Einheitendetails              | Informationen zur Divera-Einheit         |
| Nutzerdetails                 | Nutzerdaten und -informationen           |
| Nutzerstatus                  | Aktueller Status der Nutzer               |
| Verfügbarkeiten              | Verfügbarkeit je Status                  |
| Fahrzeugdaten & -positionen   | Daten und Standorte der Fahrzeuge        |
| Fahrzeugeigenschaften         | Individuelle Fahrzeugeinstellungen       |
| Berechtigungen                | Nutzer- und Einheitenberechtigungen      |
| Nachrichtenkanäle             | Kanäle für den Nachrichtenaustausch      |
| Kalendereinträge              | Termine aus Divera                        |

---

### 📤 Datenübergabe (Aktionen)

Divera-Endpunkte sind als **Aktionen in Home Assistant** umgesetzt und ermöglichen das Senden von Daten an Divera.

| **Aktion**                          | **Beschreibung**                          |
|-------------------------------------|------------------------------------------|
| Nutzerstatus setzen                 | Ändert den Status eines Nutzers          |
| Alarm erstellen/ändern/abschließen | Verwaltung von Alarmen                   |
| Fahrzeugdaten aktualisieren         | Position, Status & Eigenschaften          |
| Einsatzrückmeldungen                | Rückmeldungen zu Einsätzen               |
| Nachrichten versenden                | Senden von Nachrichten                    |
| Mitteilungen erstellen              | Erstellung von Mitteilungen               |

> **Hinweis:** Detaillierte Beschreibungen zu Parametern und Nutzung finden sich weiter unten unter [Aktionen](#-aktionen).

---
---
## 💡 Roadmap & Mitwirkung

📌 **Geplante Funktionen** finden sich in den [Issues](https://github.com/moehrem/DiveraControl/issues).
**Beteilige dich gerne an Diskussionen oder der Entwicklung!**

💡 **Neue Vorschläge** können als Issue eingereicht werden.

---
## ❌ Nicht unterstützt

Folgende Divera-Endpunkte sind **nicht geplant**:

| **Funktion**                          | **Begründung**                          |
|---------------------------------------|----------------------------------------|
| Löschen/Archivieren von Alarmen        | Nicht im Scope der Integration          |
| Terminverwaltung (CRUD)               | Komplexität & Berechtigungsmanagement   |
| Anhänge hinzufügen                    | Technische Einschränkungen             |
| Leitstellen-Funktionen                | Zielgruppe sind Einheiten, nicht Leitstellen |
| PRO-Version-Funktionen               | Einheitenübergreifende Verwaltung       |

---

## 📂 Installation

Für diesen Stand ist in HACS Home Assistant Core ab 2026.9.4 vorgesehen. Das ist die älteste hier getestete Version. Der Schutz vor doppelten Schreibversuchen benötigt die Client-Middleware von aiohttp ab 3.12.

### 🏆 **HACS (empfohlen)**

1. [HACS installieren](https://www.hacs.xyz/docs/use/)
2. [![HACS Repo hinzufügen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=moehrem&repository=diveracontrol&category=Integration)
3. **Installieren:** Unten rechts auf **"Herunterladen"** klicken.

---
### 🔧 **Manuelle Installation**

1. [Letzten Release](https://github.com/moehrem/DiveraControl/releases/latest) herunterladen
2. Dateien nach `config/custom_components/diveracontrol` extrahieren

---
---
## ⚙️ Einrichtung

---
### Heimmodus für eine reine Anzeige

Wähle bei der Einrichtung oder in den Einheiteneinstellungen **Heimmodus**. Er gilt für alle Nutzer dieser Einheit. Pro Zugang erscheint nur die Anzahl offener Alarme. Bei fehlenden oder ungültigen Alarmdaten gilt der Zustand als unbekannt oder nicht verfügbar. Verwende nur einen bekannten Zahlenwert für Automationen. Die Anzeige ersetzt keine Alarmierung.

Die Integration empfängt weiterhin die vollständige Antwort von `pull/all`. Im Heimmodus speichert der Koordinator nur die Anzahl. Es gibt keine zusätzlichen Fahrzeugabfragen, persönlichen Geräte, Alarmereignisse, Tracker, Kalender oder Schreibzugriffe. Home Assistant speichert weiterhin Kontodaten und Schlüssel. Verwende einen freigegebenen Zugang mit minimalen Rechten und schütze die Sicherungen. Einheitenname und Benutzerzuordnung bleiben in der Konfiguration sichtbar.

Fehlt nach einer Offline-Migration von Version 1 die Einheiten-ID, prüft die Integration die gespeicherte Nutzerzuordnung beim nächsten Verbindungsaufbau. Nur eine eindeutige Zuordnung wird übernommen.

Die Kontonummer folgt der Reihenfolge in der Konfiguration, auch bei einem Ausfall. Das Löschen eines alten Geräts im Heimmodus entfernt den Zugang nicht. Verwenden zwei Einheiten dieselbe Nutzerzuordnungs-ID (UCR), blockiert die Integration die mehrdeutige Zuordnung. Prüfe in diesem Fall die eingerichteten Einheiten und Server.

Der Vollmodus bleibt voreingestellt. Er kann Einsatzdaten in Zuständen, Attributen, Ereignissen, Automationsspuren und im wiederherstellbaren letzten Alarm enthalten. Ein Wechsel zum Heimmodus löscht keine alten Registereinträge, Verlaufsdaten oder Sicherungen. Wähle den Heimmodus gleich bei der ersten Einrichtung und prüfe beim Wechsel bestehende Automationen.

### 🔑 Authentifizierung

Für die Einrichtung werden **Benutzername & Passwort** oder ein **API-Schlüssel** benötigt.

#### 👤 Nutzerformen in Divera
| **Nutzertyp**               | **Beschreibung**                          | **Empfohlen?** |
|-----------------------------|------------------------------------------|----------------|
| Persönlicher/regulärer Nutzer | Volle Berechtigungssteuerung            | ✅ **Ja**       |
| Monitornutzer               | Eingeschränkte Berechtigungen           | ✅ **Ja**       |
| Systembenutzer              | Technischer Nutzer, berechtigungsabhängig | ⚠️ Eingeschränkt |
| Fahrzeugnutzer              | Fahrzeugspezifische Daten                 | ⚠️ Eingeschränkt |

> **Hinweis:**
> - Für eine **volle Berechtigungssteuerung** sollten **persönliche oder Monitornutzer** verwendet werden.
> - System-/Fahrzeugnutzer funktionieren **technisch**, unterliegen aber **Divera-internen Beschränkungen** (z. B. Rückgabe von TETRAcontrol-Daten).
> - Wähle den API-Schlüssel direkt im ersten Schritt. Nach abgelehnter Passwortanmeldung erscheint dieselbe Eingabemaske.

#### 🔑 API-Schlüssel
Der Schlüssel findet sich:
- **Persönlicher Nutzer:** *"Einstellungen" → "Debug"*
- **Einheit:** *"Verwaltung" → "Schnittstellen"*
- **System-/Monitornutzer:**Jeweilige Verwaltungsoptionen

> **Wichtig:** Jede Kombination aus **Nutzer + Einheit** kann **nur einmal registriert** werden.
> Ein Nutzer kann jedoch **mehrfach** für verschiedene Einheiten hinzugefügt werden.

---
### ⏳ Abfrageintervalle

Die Intervalle werden **je Einheit** konfiguriert:

| **Intervall**               | **Beschreibung**                          | **Empfohlener Wert** |
|-----------------------------|------------------------------------------|----------------------|
| **Außerhalb von Einsätzen** | Längeres Intervall für normale Abfragen | 60s                |
| **Während eines Einsatzes**| Kürzeres Intervall bei aktiven Alarmen   | 30s                |

> **Hinweis:**
> - Die Integration fragt **regelmäßig aktiv** Daten bei Divera ab.
> - **Minimalwert: 5s** (kürzere Intervalle sind nicht möglich, um die Serverlast zu begrenzen).
> - Nur offene Alarme aktivieren das kürzere Intervall. Bei einer Störung kann der angezeigte Stand veraltet sein.

---
### 📅 Kalenderfilter pro Benutzer

Unter **Einstellungen → Geräte & Dienste → DiveraControl → Konfigurieren → Kalenderfilter** kann für jeden Benutzer (UCR) der Kalender separat gefiltert werden.

- **Persönliche Adressierung:** alle Termine (Standard), nur persönlich adressierte oder nur nicht adressierte Termine.
- **Teilnahmestatusfilter:** optional aktivieren und die gewünschten Status (keine Rückmeldung, zugesagt, unsicher, abgesagt) auswählen. Mehrere Status sind kombinierbar.
- **Termine ohne Antwortmöglichkeit:** bei aktivem Teilnahmestatusfilter gesondert ein- oder ausblenden.

Beispiel: Wähle „Nur persönlich adressierte Termine“, aktiviere den Teilnahmestatusfilter, markiere „Noch keine Rückmeldung“ und „Zugesagt“ und deaktiviere „Termine ohne Antwortmöglichkeit anzeigen“.

Die Filter wirken auf die bestehende Kalenderentität und werden nach dem Speichern durch Neuladen der Integration übernommen. Ohne aktivierte Filter bleiben alle bisherigen Termine sichtbar. Die Filter ändern keine DIVERA-Berechtigungen oder Termine und benötigen keine zusätzlichen API-Abfragen.

Beim Upgrade werden vorhandene Benutzer automatisch mit deaktivierten Standardfiltern ergänzt. Die bisherigen Zugangsdaten bleiben erhalten.

---

### 🌐 Basis-URL

Standard ist `https://app.divera247.com/`. Verwende nur vertrauenswürdige HTTPS-Adressen ohne eingebettete Zugangsdaten, Abfrage oder Fragment. Weiterleitungen sind gesperrt. Der Schlüssel wird als URL-Parameter übertragen. Vermeide URL-Protokolle auf Proxys. Für einen Serverwechsel oder eine bisherige HTTP-Adresse richte die Einheit mit dem endgültigen HTTPS-Ziel und frischen Zugangsdaten neu ein.

### 🔁 Re-Konfiguration

Über das Zahnrad der Einheit änderst du beide Intervalle und den Heimmodus. Ein neuer API-Schlüssel muss zur bisherigen Einheit und Nutzerzuordnung passen. Bei abgewiesenem Schlüssel (HTTP 401) bietet Home Assistant die erneute Anmeldung an. Gesunde Konten derselben Einheit laufen weiter. Bei vorübergehenden Ausfällen versucht Home Assistant den Abruf erneut.

---
---
## 🔨 Benutzung

---
### 📟 Aktionen

Es werden für jedes Gerät/jeden Nutzer verschiedene Aktionen bereitgestellt. Diese können in **Automationen, Dashboards oder Skripten** genutzt werden.

| **Aktion**                          | **Parameter** (Beispiele)               | **Beschreibung**                          | **Berechtigung**          |
|-------------------------------------|-----------------------------------------|------------------------------------------|---------------------------|
| **Alarm erstellen**                 | `title`, `message`, `priority`          | Erstellt einen neuen Alarm               | Admin/Einheitenbesitzer    |
| **Alarm ändern**                    | `alarm_id`, `title`, `message`          | Bearbeitet einen bestehenden Alarm       | Admin                     |
| **Alarm öffnen/schließen**          | `alarm_id`, `status`                    | Ändert den Alarmstatus                   | Admin                     |
| **Alarm bestätigen** | `alarm_id`, `id`, `note` | Einsatzrückmeldung | Alarmberechtigung |
| **Nutzerstatus setzen**             | `status_id`                             | Ändert den Status des Nutzers            | Persönlicher Nutzer       |
| **Nachricht senden**                | `channel_id`, `message`                 | Sendet eine Nachricht                     | Abhängig vom Kanal         |
| **Mitteilung erstellen**            | `title`, `message`, `recipients`        | Erstellt eine Mitteilung                 | Admin                     |
| **Fahrzeugbesatzung ändern**         | `vehicle_id`, `user_ids`                | Wechselt die Besatzung                   | Admin/Fahrzeugnutzer      |
| **Fahrzeugeigenschaften ändern**   | `vehicle_id`, `property`, `value`       | Aktualisiert Eigenschaften               | Admin                     |
| **Fahrzeugstatus ändern**           | `vehicle_id`, `status`, `latitude`, `longitude` | Position & Status | Admin/Fahrzeugnutzer |
| **Datenaktualisierung anfordern**  | –                                       | Erzwingt einen sofortigen Abruf          | Alle Nutzer               |

> **💡 Tipps:**
> - Aktionen sind **geräteabhängig** → Wähle als Auslöser das **Nutzer-Gerät** in Home Assistant.
> - In Dashboards können Buttons mit Aktionen verknüpft werden (Auswahlhilfen verfügbar).
> - **Testen:** Unter *"Einstellungen" → "Entwicklungswerkzeuge" → "Aktionen"* können Aktionen manuell getestet werden.
> - [Dokumentation zu Aktionen in Home Assistant](https://www.home-assistant.io/docs/scripts/perform-actions/)

---
### 📟 Auslöser

Die Integration stellt Auslöser zu jedem Gerät/Nutzer bereit. Sie können in **Automationen** genutzt werden.

> **💡 Hinweis:** Wähle in der Automation als Auslöser den Typ **"Gerät"** und danach das Divera-Gerät aus. Die Auslöser erscheinen nicht in der Suche nach "Ziel", da sie nicht an eine Entität gebunden sind.

| **Auslöser**                    | **Bedingung zur Auslösung**            |
|---------------------------------|----------------------------------------|
| **Alarm geöffnet**              | Ein neuer, offener Alarm ist eingegangen |
| **Alarm aktualisiert**          | Ein offener Alarm hat sich geändert oder ein geschlossener Alarm wurde wieder geöffnet |
| **Alarm geschlossen**           | Ein offener Alarm wurde geschlossen   |
| **Alle Alarme geschlossen**     | Der letzte offene Alarm wurde geschlossen oder archiviert |

Einzelne Alarmereignisse enthalten im Vollmodus Alarmdaten. „Alle Alarme geschlossen“ enthält keine einzelnen Alarmdaten. Der erste vollständige Abruf nach dem Laden setzt den Ausgangszustand. Bereits offene Alarme, auch während einer Unterbrechung eingegangene, sind im Zähler sichtbar und lösen kein neues Geräteereignis „Alarm geöffnet“ aus.

#### ⚠️ Wichtige Hinweise zu Aktionen

- Wähle Alarm- und Fahrzeugentitäten des jeweiligen Geräts oder gib die DIVERA-ID direkt an. Umbenennungen ändern das Ziel nicht. Bei mehreren Fahrzeugen werden doppelte IDs zusammengefasst und alle Rechte vorab geprüft. Einzelne Aufträge können trotzdem fehlschlagen. Prüfe vor einem erneuten Versuch, welche Änderungen DIVERA bestätigt hat.
- „Letzter Alarm“ verwendet bei mehreren Einträgen die höchste eindeutige numerische Alarmnummer im aktuellen Abruf. Wenn Nummern neu beginnen können, verwende die konkrete Alarm-ID. Ein nur noch gespeicherter Alarm ist kein automatisches Schreibziel. Der Nutzerstatus zeigt den abgerufenen Stand.
- Direkte Schreibaktionen und Änderungen über Auswahlfelder erfordern HA-Administratorrechte. Automationen ohne Benutzerkontext können weiterhin schreiben. Prüfe deshalb, wer sie auslösen darf. Für alle gelten die DIVERA-Rechte, der Heimmodus und die letzte erfolgreiche Aktualisierung. Nach einem fehlgeschlagenen Abruf sind Änderungen bis zur Erholung gesperrt.
- Nach einer Schreibanfrage mit unklarem Ergebnis wird der Zustand erneut abgefragt. Die Integration sendet den Auftrag nicht automatisch erneut. Prüfe DIVERA, bevor du manuell wiederholst.
- **Entitäten:** Steuerelemente (z. B. Nutzerstatus, Fahrzeugstatus) werden **nur für Nutzer mit entsprechenden Schreibrechten** erstellt; andernfalls werden **read-only Sensoren** angelegt. Änderungen der Divera-Berechtigungen werden **dynamisch** übernommen.

---
### 🧩 Entitäten (Überblick)

Die Integration erzeugt **dynamisch Entitäten** je Einheit:

| **Plattform**       | **Entitäten** (Beispiele)                          | **Zweck**                          |
|---------------------|---------------------------------------------------|------------------------------------|
| **Steuerelemente**  | Nutzerstatus setzen, Fahrzeugstatus (FMS) setzen     | Statusänderung per Klick – **nur mit Schreibrechten** (sonst read-only Sensor) |
| **Sensoren**        | Verfügbarkeiten, Offene-Alarme-Zähler, Letzter Alarm, Diagnose-Sensoren | Datenabfrage & Monitoring |
| **Events**          | Alarm-Events (geöffnet, aktualisiert, geschlossen) je nicht archiviertem Alarm | Alarm-Verfolgung in Automationen   |
| **Device Tracker**  | Alarmpositionen, Fahrzeugpositionen               | Standortverfolgung in Karten        |
| **Kalender**        | Termine aus Divera                                 | Integration in Kalender-Views      |

---
---
## ⁉️ Fehleranalyse

Die Integrationsdiagnose enthält nur Version, Heimmodus, Intervalle und Zähler für Konten und Aktualisierungen. Überprüfe auch die von Home Assistant ergänzten Informationen. Teile keine Rohprotokolle, Diagnosedateien oder Screenshots mit echten Einsatzdaten. Nutze erfundene Beispiele.

### Zusätzliche Aktualisierungen

Im Vollmodus kann eine HA-Automation mit einem Webhook die Aktion „Datenaktualisierung anfordern“ auslösen. Die periodischen Abfragen laufen weiter. Für die normale Einrichtung ist kein eingehender Webhook erforderlich.

Bei großen Fahrzeugbeständen können Zusatzattribute fehlen. Die Abfragen teilen sich zwei Sekunden und laufen mit höchstens vier parallelen Anfragen pro Konto. Veraltete Werte werden nicht übernommen.

---

## 🤖 Hinweis zur Erstellung

Teile dieses Projekts (Code, Tests, Dokumentation) wurden mit KI-Unterstützung erstellt und manuell geprüft. Fehler sind nicht ausgeschlossen – melde sie gerne als [Issue](https://github.com/moehrem/DiveraControl/issues).
