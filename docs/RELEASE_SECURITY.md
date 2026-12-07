# Release-Workflow: Sicherheitsdesign

Dieses Repository ist öffentlich. Deshalb sind auch die Logs und Artefakte seiner
Workflows öffentlich. `.github/workflows/release.yml` ist darauf ausgelegt.

| Job | Environment / Rechte | Aufgabe |
|---|---|---|
| `build` | `source` (nur `main`), `contents: read` | Quellcode mit Nur-Lese-Deploy-Key holen, Regressionstests, Windows-Build, Installer, APK (Wegwerf-Signatur) |
| `windows-test` | keine Secrets, `contents: read` | stille Installation, headless Start, Launcher-Update mit Prüfsumme, Deinstallation |
| `sign` | `release` (Freigabe durch den Owner, nur `main`), `contents: read` | einziger Job mit dem Android-Schlüssel; signiert das APK mit einem per Prüfsumme fixierten apksigner (`scripts/sign_apk.sh`) |
| `publish` | `source`, `contents: write` | Manifest und Prüfsummen, Entwurf → Prüfung → `latest` |
| `cleanup` | `actions: write` | löscht die Artefakte des Laufs |

Regeln (automatisch geprüft mit `python3 scripts/check_release_workflow.py`):
- Der Workflow startet nur von Hand (`workflow_dispatch`) und nur von `main`. Es gibt keine Pull-Request-Trigger.
- Werkzeugausgaben bleiben auf dem Runner. Im Log stehen nur feste Statuszeilen, keine Logauszüge, kein Quelltext.
- Artefakte enthalten nur Binärdateien, die mit dem Release ohnehin veröffentlicht werden. Sie werden höchstens 1 Tag aufbewahrt und am Ende jedes Laufs gelöscht. Es gibt keine Caches.
- Es werden nur GitHub-eigene Actions verwendet, auf Commit-SHA fixiert.
- Secrets gelangen nur in den Job, der sie braucht. Passwörter laufen nur über Umgebungsvariablen. Kein `${{ }}` steht in Shell-Skripten.
- Der Signier-Job checkt keinen Quellcode aus und führt nichts aus dem Build aus.
- `dry_run=true` (Standard): vollständiger Lauf mit einem im Lauf erzeugten Wegwerf-Schlüssel. Der Entwurfs-Release wird wieder gelöscht, und es wird nichts veröffentlicht.
