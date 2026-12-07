#!/usr/bin/env python3
"""Static safety checks for .github/workflows/release.yml and scripts/sign_apk.sh.

The downloads repository is PUBLIC: its workflow logs and artifacts are public.
These checks lock in the security design (docs/RELEASE_SECURITY.md) so that a later
edit cannot silently weaken it. Run before every change to the release workflow:

    python3 scripts/check_release_workflow.py      (exit 0 = all checks passed)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github/workflows/release.yml"
SIGN = ROOT / "scripts/sign_apk.sh"

ALLOWED_ACTIONS = {"actions/checkout", "actions/upload-artifact", "actions/download-artifact",
                   "actions/setup-java", "actions/setup-dotnet"}
KEY_SECRETS = {"LOOT_ANDROID_KEYSTORE_BASE64", "LOOT_ANDROID_KEYSTORE_PASSWORD", "LOOT_ANDROID_KEY_ALIAS",
               "LOOT_CONTENT_SIGNING_KEY"}
SIGN_CONTENT = ROOT / "scripts/sign_content.sh"
JOB_PERMISSIONS = {
    "build": {"contents": "read"},
    "windows-test": {"contents": "read"},
    "sign": {"contents": "read"},
    "publish": {"contents": "write"},
    "cleanup": {"actions": "write"},
}

failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


text = WF.read_text(encoding="utf-8")
wf = yaml.load(text, Loader=yaml.BaseLoader)  # BaseLoader: "on" stays a string key
jobs = wf["jobs"]

# --- triggers / global ----------------------------------------------------------
check(list(wf["on"].keys()) == ["workflow_dispatch"], "only workflow_dispatch triggers the workflow")
check(wf.get("permissions") == {"contents": "read"}, "default token permission is contents: read")
check(set(jobs) == set(JOB_PERMISSIONS), "jobs are exactly build, windows-test, sign, publish, cleanup")
for name, perms in JOB_PERMISSIONS.items():
    check(jobs[name].get("permissions") == perms, f"job {name} has only {perms}")
for name in ("build", "sign", "publish"):
    check(jobs[name].get("if") == "github.ref == 'refs/heads/main'", f"job {name} runs only from main")
check(jobs["build"].get("environment") == "source" and jobs["publish"].get("environment") == "source",
      "deploy key only via environment 'source' (build, publish)")
check(jobs["sign"].get("environment") == "${{ inputs.dry_run && !inputs.real_key && 'dry-run' || 'release' }}",
      "sign job uses environment 'release' (main only) unless a dry run without the real key")
check(jobs["sign"]["needs"] == ["build", "windows-test"], "signing starts only after build and Windows tests")
check(jobs["publish"]["needs"] == ["build", "windows-test", "sign"], "publish needs the approved sign job")
check(jobs["cleanup"].get("if") == "always()", "artifact cleanup always runs")

# --- actions: GitHub-owned only, pinned to full commit SHAs ------------------------
uses = re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", text, re.M)
check(bool(uses), "workflow uses actions")
for u in uses:
    name, _, ref = u.partition("@")
    check(name in ALLOWED_ACTIONS and re.fullmatch(r"[0-9a-f]{40}", ref) is not None,
          f"{u} is a GitHub-owned action pinned to a commit SHA")
check("actions/cache" not in text and not re.search(r"^\s*cache:", text, re.M), "no caches")

# --- steps -------------------------------------------------------------------------
for jname, job in jobs.items():
    for step in job.get("steps", []):
        label = f"{jname}: {step.get('name') or step.get('uses')}"
        run = step.get("run", "")
        if run:
            check("${{" not in run, f"{label}: no expression interpolated into the shell script")
            check(not re.search(r"\bset -x\b|\bset -o xtrace\b", run), f"{label}: no shell tracing")
            check(not re.search(r"\btail\b|\bcat \"?\$(log|RUNNER_TEMP/[a-z_]+\.log)", run),
                  f"{label}: no log contents printed")
        w = step.get("with", {})
        if step.get("uses", "").startswith("actions/checkout"):
            check(w.get("persist-credentials") == "false", f"{label}: credentials not persisted")
            if "ssh-key" in w:
                check(jname in ("build", "publish") and w["ssh-key"] == "${{ secrets.LOOT_SOURCE_DEPLOY_KEY }}"
                      and w.get("token") == "${{ secrets.LOOT_SOURCE_READ_TOKEN || github.token }}",
                      f"{label}: source credentials (deploy key or read token) only in build/publish checkouts")
        if step.get("uses", "").startswith("actions/upload-artifact"):
            check(w.get("retention-days") == "1", f"{label}: artifact kept at most 1 day")
            check(w.get("path") in ("${{ runner.temp }}/win", "${{ runner.temp }}/apk", "signed"),
                  f"{label}: artifact holds only release binaries")

# Secrets: the Android key only in the sign step, the deploy key only in checkouts.
for secret in KEY_SECRETS:
    where = [j for j, job in jobs.items() if f"secrets.{secret}" in yaml.dump(job)]
    check(where == ["sign"], f"{secret} referenced only in job sign")
sign_steps = [s for s in jobs["sign"]["steps"] if any(k in yaml.dump(s) for k in KEY_SECRETS)]
check(len(sign_steps) == 1 and sign_steps[0].get("id") == "sign", "Android key reaches exactly one step")
for k in KEY_SECRETS:
    check(f"(!inputs.dry_run || inputs.real_key) && secrets.{k}" in text,
          f"{k} is read only in real runs or approved real-key dry runs")
check(len(re.findall(r"secrets\.LOOT_SOURCE_DEPLOY_KEY", text)) == 2, "deploy key referenced exactly twice")
check(len(re.findall(r"secrets\.LOOT_SOURCE_READ_TOKEN", text)) == 2, "read token referenced exactly twice")
check(not re.search(r"secrets\.(?!LOOT_SOURCE_DEPLOY_KEY|LOOT_SOURCE_READ_TOKEN|LOOT_ANDROID_|LOOT_CONTENT_SIGNING_KEY\b)", text), "no other secrets used")

# Sign job: no private source, nothing from the build is executed.
sign_dump = yaml.dump(jobs["sign"])
check("SOURCE_REPO" not in sign_dump and "ssh-key" not in sign_dump and "LOOT_SOURCE_" not in sign_dump, "sign job never checks out the private source")
check(not re.search(r"\b(python3?|godot|chmod|\./unsigned|unsigned/[^\" ]*\.sh)\b", sign_dump),
      "sign job executes no build output")

# --- dry run ------------------------------------------------------------------------
check(jobs["sign"]["steps"][3]["env"]["PIN"] == "${{ inputs.dry_run && !inputs.real_key && 'dry-run' || env.PINNED_CERT }}",
      "dry run signs with a throw-away key, real runs with the pinned certificate")
check("trap 'gh release delete" in text and "DRY RUN OK" in text, "dry run deletes its draft release")
inputs = wf["on"]["workflow_dispatch"]["inputs"]
check(inputs["dry_run"]["default"] == "true", "dry run is the default")
check(inputs["real_key"]["default"] == "false", "real key is off by default")
check(inputs["version_code"]["default"] == "auto", "version code is chosen automatically by default")
check(re.fullmatch(r"[0-9a-f]{64}", wf["env"]["PINNED_CERT"]) is not None, "pinned certificate is a SHA-256")
check('[[ "$SIGNER" == "$PINNED_CERT" ]]' in text and "source pins another certificate" in text,
      "real-key APK must carry the pinned certificate, and the source must pin the same one")
check("(( CODE > latest ))" in text and "already exists" in text, "version code is unique and increasing")
check("PASS manipulated release rejected" in text, "launcher test rejects a manipulated release")
check("PASS rollback" in text and "rejected.version" in text, "launcher test rolls back a build that crashes at start and never re-offers it")

# --- sign_apk.sh ------------------------------------------------------------------------
s = SIGN.read_text(encoding="utf-8")
check("5993499f3229a021b89f87088c57242aeefaa62316bf3d69da7de40bfd5350f1" in s
      and "00ef9948f843fe395d2440ae3ef41405b8040a6d5d46493bd1902ac0ee6deae7" in s,
      "apksigner from Google build-tools 35.0.1, zip and jar checksum-pinned")
check("--ks-pass env:KS_PASS --key-pass env:KS_PASS" in s and "-storepass:env KS_PASS" in s,
      "passwords only via environment variables")
check(not re.search(r"(storepass|keypass|ks-pass|key-pass)[: ]+(?!env)", s), "no password on a command line")
check("trap 'rm -rf \"$tmp\"' EXIT" in s and "umask 077" in s, "keystore in a private temp dir, always deleted")
check(not re.search(r"echo[^\n]*\$\{?KS_(PASS|B64|ALIAS)", s) and "set -x" not in s, "secrets never printed")
check("--v1-signing-enabled false --v4-signing-enabled false" in s, "v2+v3 signature only")
check("bom=$'\\xef\\xbb\\xbf'" in s and s.count('#"$bom"') == 3, "secrets stored from Windows (UTF-8 BOM, CRLF) are cleaned")
check("exactly one signer" in s and "nothing signed" in s, "pinned certificate and single signer enforced")

# --- content pack (in-game updates without reinstalling) --------------------------------
c = SIGN_CONTENT.read_text(encoding="utf-8")
check("umask 077" in c and "trap 'rm -rf \"$tmp\"' EXIT" in c, "content key only in a private temp dir, always deleted")
check(not re.search(r"echo[^\n]*\$\{?(CONTENT_KEY|key)\b", c) and "set -x" not in c, "content key never printed")
check("rsa_keygen_bits:3072" in c and "openssl dgst -sha256 -sign" in c and "openssl dgst -sha256 -verify" in c,
      "RSA-3072 / SHA-256 signature, verified before it is written")
check("LOOT-LAUNCH-CONTENT-V1\\n%s\\n%s\\n%s\\n%s\\n" in c, "signed text = the format the game verifies")
check("nothing signed" in c and 'dry_pub=""; if [[ "$PIN" == "dry-run" ]]' in text,
      "real runs never fall back to a throw-away content key")
check("--content-key \"$content_key\"" in text and "content_key=src/updates/content_public_key.pem" in text,
      "published content pack must verify against the key built into the tested game")
check('"dist/loot-launch-content-$CODE.pck"' in text and "./*.pck > SHA256SUMS" in text,
      "content pack is a release asset and in SHA256SUMS")

# --- compatibility with the live server ------------------------------------------------
check("Live server compatibility" in text and "minimum <= client <= server" in text
      and "release held" in text, "clients are published only if the live server accepts their protocol")
pub_names = [s.get("name", "") for s in jobs["publish"]["steps"]]
check(pub_names.index("Live server compatibility") < pub_names.index("Final manifest and checksums"),
      "server compatibility is checked before anything is uploaded")

# --- auto-release.yml: schedule only, no Android key, dispatches release.yml -------------
AUTO = ROOT / ".github/workflows/auto-release.yml"
atext = AUTO.read_text(encoding="utf-8")
awf = yaml.load(atext, Loader=yaml.BaseLoader)
check(set(awf["on"].keys()) == {"schedule", "workflow_dispatch"}, "auto release runs only on schedule or by hand")
check(awf.get("permissions") == {"contents": "read"}, "auto release default token is read-only")
check(set(awf["jobs"]) == {"decide"}, "auto release has a single decide job")
ajob = awf["jobs"]["decide"]
check(ajob.get("if") == "github.ref == 'refs/heads/main'" and ajob.get("environment") == "source",
      "auto release reads the source only from main via environment 'source'")
check(ajob.get("permissions") == {"contents": "read", "actions": "write"}, "auto release may only read and start workflows")
check("LOOT_ANDROID_" not in atext and "-f real_key=false" in atext and "real_key=true" not in atext,
      "auto release never touches the Android key itself")
check(len(re.findall(r"gh workflow run (\S+)", atext)) == 1 and "gh workflow run release.yml" in atext,
      "auto release only dispatches release.yml")
check("-f dry_run=false" in atext and "-f version_code=auto" in atext and 'source_ref="$head"' in atext,
      "auto release publishes exactly the checked commit with an automatic version code")
check("already failed" in atext and "A release is running" in atext and "no client build" in atext,
      "no duplicate, retry-loop or docs-only builds")
for u in re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", atext, re.M):
    name, _, ref = u.partition("@")
    check(name in ALLOWED_ACTIONS and re.fullmatch(r"[0-9a-f]{40}", ref) is not None, f"auto: {u} pinned")
for step in ajob["steps"]:
    if step.get("run"):
        check("${{" not in step["run"], f"auto: {step.get('name')}: no expression in the shell script")
    if step.get("uses", "").startswith("actions/checkout"):
        check(step["with"].get("persist-credentials") == "false" and step["with"].get("sparse-checkout") == "updates",
              "auto: source checkout keeps no credentials and reads history only")

print()
if failures:
    print(f"{len(failures)} check(s) FAILED")
    sys.exit(1)
print("All release workflow safety checks passed")
