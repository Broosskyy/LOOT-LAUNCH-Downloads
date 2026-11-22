# LOOT LAUNCH – Beta Downloads

Hier werden ausschließlich **freigegebene Beta-Versionen** des Spiels LOOT LAUNCH
für **Windows x64** und **Android ARM64** zum Testen bereitgestellt.

Das eigentliche Spielprojekt und der Godot-Quellcode bleiben in einem
**separaten privaten Repository**. Hier sind nur fertige Installationsdateien
und die dazugehörigen Versionsinformationen öffentlich.

## Downloads

[Alle Beta-Releases ansehen](https://github.com/Broosskyy/LOOT-LAUNCH-Downloads/releases)

**Wichtig:** Solange dort kein Release existiert, stehen noch **keine**
öffentlich freigegebenen Beta-Dateien bereit. Bitte keinen Downloadlink
aus einer zukünftigen Version als bereits verfügbar behandeln.

### Windows
Bei einem freigegebenen Release die Datei
`Loot-Launch-Windows-x64.zip` herunterladen, entpacken und anschließend
**`LootLaunch.exe`** starten. Der Starter prüft vor dem Spieleinstieg,
ob ein neuerer freigegebener Beta-Build verfügbar ist. Die eigentliche
Spieldatei heißt `LootLaunchGame.exe` und sollte nicht direkt gestartet werden.

### Android
Die freigegebene APK herunterladen und über Android installieren. Ab der
ersten dauerhaft signierten Beta-APK wird beim Öffnen vor dem Spieleinstieg
auf neue Beta-Versionen geprüft. Die Installation einer neueren APK muss
Android weiterhin bestätigen.

**Achtung zur Migration:** Frühere Android-Test-APKs sind teils mit
temporären Debug-Signaturen erstellt worden. Die erste stabil signierte
Beta-APK benötigt daher ggf. eine einmalige Neuinstallation. Vorher
nicht synchronisierte lokale Daten sichern.

## Automatische Beta-Updates

Der öffentliche Versionsnachweis ist nach der ersten Veröffentlichung
unter dieser Adresse erreichbar:

https://github.com/Broosskyy/LOOT-LAUNCH-Downloads/releases/latest/download/manifest.json

Eine Änderung im privaten GitHub-Quellcode löst **kein** automatisches
Spieler-Update aus. Nur vollständig gebaute, geprüfte und ausdrücklich
freigegebene Beta-Releases werden als neue Version veröffentlicht.

Die Downloads sind derzeit Testsoftware. Es können Fehler auftreten;
native Windows-Beta-Binaries sind möglicherweise noch nicht digital
code-signiert (SmartScreen-Warnung).
