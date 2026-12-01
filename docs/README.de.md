# Dokumentation

[English](README.md) | **Deutsch**

Die Anleitungen für Teltonika Control. Die [Haupt-README](../README.de.md)
beschreibt jede Funktion, jede Option und die Fehlersuche; die Seiten hier
gehen bei Einrichtung, Dashboards und dem Alltag mehr in die Tiefe. Jede Seite
gibt es auch auf Englisch, der Link steht oben auf der Seite.

## Wo du anfängst

| Ich möchte... | Lies |
|---|---|
| Meinen Router zum ersten Mal mit Home Assistant verbinden | [Erste Schritte](getting-started.de.md) |
| Ein fertiges Dashboard für unterwegs | [Dashboard](dashboard.de.md) |
| Portweiterleitungen und Firewall-Regeln aus Home Assistant schalten | [Firewall-Dashboard](firewall-dashboard.de.md) |
| Benachrichtigt werden oder Home Assistant reagieren lassen | [Automatisierungsbeispiele](automation-examples.de.md) |
| Den Router sicher und das Setup aufgeräumt halten | [Best Practices](best-practices.de.md) |

## Die Seiten

- **[Erste Schritte](getting-started.de.md)**: von einem Teltonika-RUTC- oder
  -RUTX-Router zu funktionierenden Bedienelementen in Home Assistant, in 13
  Schritten (etwa 15 Minuten): Router-Benutzer, Berechtigungen, Login-Test,
  Installation, eine erste Dashboard-Karte, Alltagsaufgaben, Optionen und die
  optionale VPN-Prüfung. Am Ende steht die Fehlersuche.
- **[Dashboard](dashboard.de.md)**: das Beispiel-Dashboard mit farbigen Pills.
  Es zeigt den aktiven Uplink, WLAN und Mobilfunkdaten und hat Buttons für das,
  was du unterwegs brauchst. Die Seite erklärt, wie du die Platzhalter-Entitäts-IDs
  ersetzt, was die Karten und die kleinen Buttons bedeuten, und die Pop-ups für
  SMS, Firmware und die Geräte im WLAN.
- **[Firewall-Dashboard](firewall-dashboard.de.md)**: ein eigenes Dashboard
  mit den Portweiterleitungen und Verkehrsregeln des Routers, nur nötig, wenn
  dein Router solche Regeln hat.
- **[Automatisierungsbeispiele](automation-examples.de.md)**: fertige
  Automatisierungen, zum Beispiel eine Warnung vor dem Datenvolumen, ein
  Hotspot mit Anmeldung, ein verlorenes WLAN, SMS-Befehle, die Position per SMS,
  eine neue Firmware in der Nacht und die Heimat-Zone, die mit dem Wohnmobil
  mitwandert.
- **[Best Practices](best-practices.de.md)**: kurze Regeln zu Router-Zugriff,
  Firewall-Schaltern, Uplinks und Hotspots, Mobilfunkdaten, Automatisierungen,
  Performance und Dashboards sowie dazu, was du tust, wenn etwas nicht
  stimmt.

## Verwandte Dateien

- [README](../README.de.md): Funktionen, Installation, Optionen und Fehlersuche
- [Changelog](../CHANGELOG.de.md): was sich in welcher Version geändert hat
- [dashboards/](../dashboards/): die Dashboard-Dateien selbst, mit einer
  `.de.yaml` zu jeder für ein Home Assistant, das auf Deutsch läuft
