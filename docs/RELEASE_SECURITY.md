# Release-Workflow: Sicherheitsdesign

Dieses Repository ist öffentlich. Deshalb sind auch die Logs und Artefakte seiner
Workflows öffentlich. `.github/workflows/release.yml` ist darauf ausgelegt.

| Job | Environment / Rechte | Aufgabe |
|---|---|---|
| `build` | `source` (nur `main`), `contents: read` | Quellcode mit Nur-Lese-Deploy-Key holen, Regressionstests, Windows-Build, Installer, APK (Wegwerf-Signatur) |
| `windows-test` | keine Secrets, `contents: read` | stille Installation, headless Start, Launcher-Update mit Prüfsumme, Deinstallation |
| `sign` | `release` (nur `main`, keine PR-/Fork-Läufe), `contents: read` | einziger Job mit dem Android-Schlüssel; signiert das APK mit einem per Prüfsumme fixierten apksigner (`scripts/sign_apk.sh`) |
| `publish` | `source`, `contents: write` | Manifest und Prüfsummen, Entwurf → Prüfung → `latest` |
| `cleanup` | `actions: write` | löscht die Artefakte des Laufs |

Regeln (automatisch geprüft mit `python3 scripts/check_release_workflow.py`):
- `release.yml` startet nur per `workflow_dispatch` (von `auto-release.yml` oder von Hand) und nur von `main`. Es gibt keine Pull-Request-Trigger.
- Werkzeugausgaben bleiben auf dem Runner. Im Log stehen nur feste Statuszeilen, keine Logauszüge, kein Quelltext.
- Artefakte enthalten nur Binärdateien, die mit dem Release ohnehin veröffentlicht werden. Sie werden höchstens 1 Tag aufbewahrt und am Ende jedes Laufs gelöscht. Es gibt keine Caches.
- Es werden nur GitHub-eigene Actions verwendet, auf Commit-SHA fixiert.
- Secrets gelangen nur in den Job, der sie braucht. Passwörter laufen nur über Umgebungsvariablen. Kein `${{ }}` steht in Shell-Skripten.
- Der Signier-Job checkt keinen Quellcode aus und führt nichts aus dem Build aus.
- `dry_run=true` (Standard): vollständiger Lauf mit einem im Lauf erzeugten Wegwerf-Schlüssel. Der Entwurfs-Release wird wieder gelöscht, und es wird nichts veröffentlicht.
- `dry_run=true` + `real_key=true`: wie oben, aber der Job `sign` nutzt das Environment `release` und den echten Schlüssel. So wird der fixierte Zertifikat-Pin vollständig geprüft. Der Entwurf wird trotzdem gelöscht, es wird nichts veröffentlicht.
- `version_code=auto` (Standard): nächste freie Nummer = höchstes `beta-v*`-Release (auch Entwürfe) + 10, beim ersten Release `FIRST_VERSION_CODE` (100030). Eine vorhandene Nummer wird nie wiederverwendet, kleinere Nummern werden abgelehnt; `concurrency: release` verhindert parallele Läufe.
- Echte Läufe und `real_key`-Testläufe brechen ab, wenn das APK nicht mit `PINNED_CERT` signiert ist oder der getestete Quellcode (`updates/release_channel.json`) einen anderen Schlüssel fixiert.
- `windows-test` prüft zusätzlich, dass der Launcher ein Update mit falscher Prüfsumme ablehnt und das installierte Spiel unverändert lässt, und dass er eine Version, die beim Start sofort abstürzt, zurückrollt und danach nicht erneut lädt.

## Inhaltspakete (Android-Updates im Spiel, seit 07.12.2026)

Jedes Release enthält zusätzlich `loot-launch-content-<code>.pck`, die Spieldaten der APK als
Godot-Paket. Der Job `sign` signiert es (`scripts/sign_content.sh`, RSA-3072, SHA-256) über
`LOOT-LAUNCH-CONTENT-V1`, Versionsnummer, Shell-Fingerabdruck, Größe und SHA-256. `publish`
nimmt es nur ins Manifest (`android.content`), wenn die Signatur zum öffentlichen Schlüssel im
getesteten Quellcode passt (`updates/content_public_key.pem`). Das Spiel prüft dieselbe Signatur
mit dem in der APK fest eingebauten Schlüssel, bevor es ein Paket verwendet. Ein fremdes oder
nachträglich ausgetauschtes Paket wird abgelehnt.

## Aktueller Release-Schlüssel

Seit 07.12.2026 (Owner-Freigabe für einen neuen Schlüssel): Zertifikat-SHA-256
`1e1e5889db55bf43324f5c043246dc3b7d5610b7fd8972d7ee46a4fa5e997404` (öffentlich, auch in
`release-signer.txt`). Der Schlüssel liegt verschlüsselt im Environment `release` und als
Sicherung auf dem Owner-PC; er wurde nie in Git, Logs oder Chats ausgegeben.

## Vollautomatischer Betrieb (seit 07.12.2026, Owner-Auftrag)

`auto-release.yml` läuft alle 30 Minuten (kostenlos, öffentliches Repo, unabhängig vom
Owner-PC) und prüft den einzigen Live-Branch `integration/loot-launch-beta-party-run-20261123`
des privaten Quell-Repos mit dem Nur-Lese-Deploy-Key:

1. Läuft gerade ein Release → nichts tun.
2. Live-Branch-Commit = `commit` im `manifest.json` des aktuellen Releases → nichts tun.
3. Seit dem letzten Release nur `docs/`, `server/`, `supabase/`, `site/` oder `*.md` geändert → kein Client-Build.
4. Ist das Release genau dieses Commits schon einmal fehlgeschlagen → warten auf den nächsten Commit (keine Endlosschleife).
5. Sonst `release.yml` mit `version_code=auto`, `dry_run=false`, `source_ref=<Commit>` starten.

`release.yml` veröffentlicht nur, wenn alle Stufen grün sind: Regressionstests (inkl.
Crossplay-Protokoll), echte Windows-Tests (Installation, Update, manipuliertes Update,
Rollback), Signatur mit dem fixierten Zertifikat, **Kompatibilität mit dem Live-Server**
(`/health`: `game_ready`, `min_protocol <= Client-Protokoll <= protocol`), dann Entwurf →
Prüfung → `latest`. Schlägt irgendetwas fehl, bleibt das bisherige Release `latest`;
nichts wird überschrieben. Eine Owner-Freigabe pro Release gibt es nicht mehr (Environment
`release`: keine Required reviewers, nur `main`).

Server und Browser: Der Live-Server akzeptiert alle Clients mit `min_protocol <= proto <= protocol`.
Ein Protokollwechsel wird abwärtskompatibel eingeführt: zuerst den Server deployen (`protocol`
erhöhen, `min_protocol` unverändert), dann erst den Client. Der Release-Check hält einen Client
zurück, dessen Protokoll der Live-Server noch nicht kennt. Alte Clients werden erst über
`LOOT_MIN_CLIENT_PROTOCOL` ausgesperrt, wenn das neue Release live ist (Pflicht-Update).

Manuell starten oder testen: Actions → *Auto release* bzw. *Release (manual)* → Run workflow
(`dry_run` an = Testlauf ohne Veröffentlichung).

Rückgängig machen: Ein fehlerhaftes Release wird nicht überschrieben. Stattdessen ein
korrigiertes Release mit höherer Nummer veröffentlichen (Commit auf dem Live-Branch genügt).
Windows-Launcher rollen ein Update, das beim Start sofort abstürzt, selbst zurück und laden
diese Nummer nicht erneut. Notfalls das fehlerhafte Release auf *Pre-release* stellen, dann
zeigt `latest` wieder auf das vorherige.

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
   - Keine Required reviewers (vollautomatischer Betrieb).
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
