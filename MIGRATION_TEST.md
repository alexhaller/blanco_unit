# Test des Branches `claude/migration-test`

Dieser Branch ist nur zum Testen auf der eigenen Home-Assistant-Installation gedacht, bevor etwas gemergt wird.

## Was sich ändert

1. **Geräte-Kennung.** Das Gerät wird über die eindeutige ID des Eintrags erkannt statt über die aktuelle Bluetooth-Adresse.
   - Gerät mit fester MAC: Die ID ist die Adresse, also dieselbe Kennung wie bisher. Es ändert sich nichts.
   - Gerät mit wechselnder (zufälliger) MAC: Das vorhandene Gerät bekommt beim Start die Geräte-ID (`dev_id`) als Kennung. Geräte-ID in HA, Bereich, eigener Name und Entitäten bleiben erhalten. Bisher entstand bei jedem Adresswechsel ein neues Gerät. Alte, leere Geräte von früheren Adresswechseln bleiben stehen und können von Hand gelöscht werden.
   - Unter BlueZ (HA OS, lokaler Adapter) wurden zufällige Adressen bisher nie erkannt. Bei einer **neuen** Einrichtung wird ein solches Gerät jetzt über seine Geräte-ID eingerichtet. Ein bestehender Eintrag behält bei Reauth und Neukonfiguration seine Adresse.
2. **Kühl- und Heiztemperatur sind jetzt Zahlen-Entitäten** (`number`) statt Auswahl-Entitäten (`select`), mit demselben Bereich (4–10 °C bzw. 60–100 °C), Schritt 1 °C und denselben Werten, die ans Gerät gehen.
   - Die Entitäts-ID ändert nur die Domäne: aus `select.<name>` wird `number.<name>`. Dieselbe ID ist nicht möglich, weil eine Entität ihre Domäne nicht wechseln kann.
   - Name, Symbol, Bereich, Labels und der Zustand deaktiviert/ausgeblendet werden übernommen.
   - Der Verlauf der alten Auswahl bleibt unter `select.<name>` und wird nicht übertragen.
   - Eine Reparaturmeldung listet die geänderten IDs auf.
3. **Antwortprüfung über Bluetooth.** Eine Antwort, die die ID einer anderen Anfrage trägt, wird abgelehnt. Die Verbindung wird dann neu aufgebaut. Die gesendeten Bytes sind unverändert.

## Installation

**Vorher ein vollständiges Backup von Home Assistant erstellen** (Einstellungen → System → Backups) und prüfen, dass es fertig ist.

Der Branch muss dafür auf GitHub liegen (er ist noch nicht gepusht).

- **HACS:** HACS → Blanco Unit (BLE) → ⋮ → *Erneut herunterladen* → bei der Version den Branch `claude/migration-test` wählen → herunterladen. Bietet HACS den Branch nicht an, von Hand installieren.
- **Von Hand:** den Ordner `custom_components/blanco_unit_ha` aus diesem Branch nach `/config/custom_components/blanco_unit_ha` kopieren und den vorhandenen Ordner ersetzen.

Danach Home Assistant neu starten.

## Nach dem Neustart prüfen

- Einstellungen → Geräte: Das Gerät ist **dasselbe** wie vorher (gleicher Bereich, gleicher eigener Name), und es gibt kein zweites Blanco-Gerät.
- Verlauf der bisherigen Sensoren (z. B. Filterkapazität) läuft ohne Lücke weiter.
- Neue Entitäten `number.<name>` für die Kühltemperatur (und die Heiztemperatur beim CHOICE.All) zeigen den aktuellen Wert. Die alten `select.…`-Temperaturen sind weg, die Auswahl der Wasserhärte ist noch da.
- Einstellungen → Reparaturen: Die Meldung „Temperatures of … are number entities now“ nennt die alten und neuen IDs.
- Automationen, Skripte, Szenen und Dashboards, die die Temperatur-Auswahl benutzen, auf `number.<name>` umstellen; die Aktion `select.select_option` wird zu `number.set_value`. Danach die Reparaturmeldung mit *Absenden* schließen.
- Einmal Wasser zapfen (Aktion `blanco_unit_ha.dispense_water`).
- Eine Einstellung ändern, z. B. die Kühltemperatur über die neue Zahl-Entität, und prüfen, dass der Wert am Gerät ankommt und so stehen bleibt.
- Reauth: in den Integrationseinstellungen eine Neuauthentifizierung mit der PIN durchspielen (oder Neu konfigurieren). Sie muss erfolgreich enden, ohne „wrong device“.
- Im Log (Einstellungen → System → Protokolle) nach Fehlern von `blanco_unit_ha` sehen.

## Zurück

**Das Backup wiederherstellen.** Nur so ist alles exakt wie vorher.

Wer ohne Backup einfach wieder die veröffentlichte Version installiert, behält die Änderungen in den Registern:

- **Geräte-Kennung:** Bei fester MAC ohne Folgen (die Kennung ist gleich). Bei wechselnder MAC erkennt die alte Version das Gerät nicht mehr an der Geräte-ID. Sie legt beim Start ein neues Gerät unter der Adresse an und verschiebt die Entitäten dorthin; Bereich und eigener Name bleiben am alten, dann leeren Gerät.
- **Temperaturen:** Die alte Version legt die `select`-Entitäten neu an. Home Assistant stellt sie aus seinem Speicher gelöschter Entitäten mit der alten ID, dem Namen und dem Bereich wieder her. Die Einträge `number.<name>` bleiben als „nicht mehr bereitgestellt“ im Entitätsregister stehen und müssen von Hand gelöscht werden. Bereits auf `number` umgestellte Automationen und Dashboards funktionieren dann nicht mehr.
- **Reparaturmeldung:** bleibt stehen, bis sie geschlossen oder ignoriert wird.
- Wird der Test-Branch später erneut installiert, wird die Auswahl wieder ersetzt und der vorhandene `number`-Eintrag wiederverwendet.
