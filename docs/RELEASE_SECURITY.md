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

## Einrichtung ohne PC (nur Browser, auch am Handy)

Ersetzt Stufe 1 des PC-Skripts. Statt des Deploy-Keys wird ein Lesetoken verwendet:
fein granuliert, nur für LOOT-LAUNCH, nur „Contents: Read-only“. Das Token wird
direkt in das Secret-Feld eingefügt, nie in einen Chat.

1. **main schützen:** Downloads-Repo → Settings → Rules → Rulesets → New ruleset →
   New branch ruleset.
   - Name `main`.
   - Enforcement status *Active*.
   - Target branches → Add target → *Include default branch*.
   - „Restrict deletions“ und „Block force pushes“ angehakt lassen → Create.
2. **Actions einschränken:** Settings → Actions → General.
   - *Allow Broosskyy, and select non-Broosskyy, actions…* wählen und nur *Allow actions created by GitHub* anhaken → Save.
   - *Require approval for all external contributors* → Save.
   - Workflow permissions: *Read repository contents and packages permissions*. „Allow GitHub Actions to create and approve pull requests“ **aus** → Save.
3. **Environment `release`:** Settings → Environments → New environment `release`.
   - *Required reviewers* anhaken, sich selbst eintragen. „Prevent self-review“ aus lassen.
   - Deployment branches and tags → *Selected branches and tags* → Add rule → Branch `main`.
   - Save protection rules. (Hier noch **keine** Secrets anlegen.)
4. **Environment `source`:** New environment `source`.
   - Deployment branches and tags → *Selected branches and tags* → Branch `main`.
5. **Lesetoken:** Profilbild → Settings → Developer settings → Personal access tokens →
   Fine-grained tokens → Generate new token.
   - Name `LOOT release read`.
   - Ablauf z. B. 1 Jahr.
   - Resource owner `Broosskyy`.
   - *Only select repositories* → `LOOT-LAUNCH`.
   - Permissions → Repository → **Contents: Read-only** (sonst nichts) → Generate → Kopieren.
6. **Token hinterlegen:** Downloads-Repo → Settings → Environments → `source` → Add environment secret.
   - Name `LOOT_SOURCE_READ_TOKEN`.
   - Wert einfügen → Add secret.
7. **Testlauf:** Actions → *Release (manual)* → Run workflow.
   - `dry_run` angehakt lassen.
   - Es wird nichts veröffentlicht, es entstehen keine Kosten.

Den Android-Schlüssel (Stufe 2) erst hinterlegen, wenn der Testlauf grün ist.

Widerrufen: Developer settings → Fine-grained tokens → Token löschen.
