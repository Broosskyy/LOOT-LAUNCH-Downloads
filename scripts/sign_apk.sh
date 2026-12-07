#!/usr/bin/env bash
# LOOT LAUNCH - sign one APK with apksigner (v2+v3) and verify the signer.
#
#   sign_apk.sh <unsigned.apk> <signed.apk> <pinned-cert-sha256 | dry-run>
#
# Real mode  : key from env KS_B64 (base64 keystore), KS_PASS, KS_ALIAS. The key's
#              certificate must equal the pinned SHA-256, otherwise nothing is signed.
# Dry-run    : a throw-away key is generated here; no secret is read.
#
# Isolation rules (checked by scripts/check_release_workflow.py):
#   - the APK is treated as data: nothing from the build is executed here;
#   - apksigner comes from Google's build-tools zip, checksum-pinned (no runner SDK);
#   - passwords only via environment variables (never on a command line);
#   - the keystore lives in a private temp dir that is always deleted;
#   - output is limited to fixed status lines (logs of the public repo are public).
set -euo pipefail
umask 077

in="${1:?unsigned apk}"; out="${2:?signed apk}"; pin="${3:?pinned cert sha256 or dry-run}"
BT_URL='https://dl.google.com/android/repository/build-tools_r35.0.1_linux.zip'
BT_SHA256='5993499f3229a021b89f87088c57242aeefaa62316bf3d69da7de40bfd5350f1'
JAR_SHA256='00ef9948f843fe395d2440ae3ef41405b8040a6d5d46493bd1902ac0ee6deae7'

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

fail() { echo "::error::$1"; exit 1; }

[[ -f "$in" ]] || fail "APK missing"
[[ "$(head -c 2 "$in")" == "PK" ]] || fail "input is not an APK/zip"
size="$(stat -c%s "$in")"; (( size > 1000000 && size < 400000000 )) || fail "unexpected APK size $size"

# --- pinned apksigner ---------------------------------------------------------
zip="${APKSIGNER_ZIP:-}"
if [[ -z "$zip" ]]; then zip="$tmp/bt.zip"; curl -fsSL --retry 3 -o "$zip" "$BT_URL"; fi
[[ "$(sha256sum "$zip" | cut -d' ' -f1)" == "$BT_SHA256" ]] || fail "build-tools checksum mismatch"
unzip -q -j "$zip" 'android-15/lib/apksigner.jar' -d "$tmp"
jar="$tmp/apksigner.jar"
[[ "$(sha256sum "$jar" | cut -d' ' -f1)" == "$JAR_SHA256" ]] || fail "apksigner.jar checksum mismatch"
JAVA="${JAVA_HOME:+$JAVA_HOME/bin/}java"; KEYTOOL="${JAVA_HOME:+$JAVA_HOME/bin/}keytool"

# --- key ----------------------------------------------------------------------
ks="$tmp/release.keystore"
if [[ "$pin" == "dry-run" ]]; then
	KS_PASS="$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')"; export KS_PASS
	alias=dryrun
	"$KEYTOOL" -genkeypair -keystore "$ks" -storetype PKCS12 -alias "$alias" -keyalg RSA -keysize 2048 \
		-validity 2 -dname 'CN=LOOT LAUNCH DRY RUN (throw-away)' -storepass:env KS_PASS > /dev/null 2>&1
	pin="$("$KEYTOOL" -exportcert -keystore "$ks" -storepass:env KS_PASS -alias "$alias" 2>/dev/null | sha256sum | cut -d' ' -f1)"
	echo "Dry run: throw-away key generated, certificate $pin"
else
	[[ "$pin" =~ ^[0-9a-f]{64}$ ]] || fail "bad pinned certificate"
	[[ -n "${KS_B64:-}" && -n "${KS_PASS:-}" && -n "${KS_ALIAS:-}" ]] || fail "Android key secrets missing in environment 'release'"
	# Secrets stored from Windows PowerShell 5.1 arrive with a UTF-8 BOM and CRLF: strip both.
	bom=$'\xef\xbb\xbf'
	KS_PASS="${KS_PASS#"$bom"}"; KS_PASS="$(printf '%s' "$KS_PASS" | tr -d '\r\n')"; export KS_PASS
	alias="${KS_ALIAS#"$bom"}"; alias="$(printf '%s' "$alias" | tr -d '\r\n')"
	KS_B64="${KS_B64#"$bom"}"
	printf '%s' "$KS_B64" | tr -d '\r\n ' | base64 --decode > "$ks" 2>/dev/null || fail "keystore secret is not valid base64"
	unset KS_B64
	"$KEYTOOL" -exportcert -keystore "$ks" -storepass:env KS_PASS -alias "$alias" -file "$tmp/cert.der" > /dev/null 2>&1 \
		|| fail "keystore password or alias does not open the key"
	actual="$(sha256sum "$tmp/cert.der" | cut -d' ' -f1)"
	[[ "$actual" == "$pin" ]] || fail "keystore is not the pinned release key - nothing signed"
	echo "Release key matches the pinned certificate"
fi

# --- sign + verify --------------------------------------------------------------
rm -f "$out"
"$JAVA" -jar "$jar" sign --ks "$ks" --ks-key-alias "$alias" --ks-pass env:KS_PASS --key-pass env:KS_PASS \
	--v1-signing-enabled false --v4-signing-enabled false --out "$out" "$in" > /dev/null 2>&1 || fail "apksigner sign failed"
rm -f "$ks" "$out.idsig"; unset KS_PASS
certs="$("$JAVA" -jar "$jar" verify --print-certs "$out" 2>/dev/null)" || fail "apksigner verify failed"
[[ "$(grep -c 'certificate SHA-256 digest' <<<"$certs")" == 1 ]] || fail "APK must have exactly one signer"
grep -q "certificate SHA-256 digest: $pin" <<<"$certs" || fail "APK signer is not the pinned certificate"
echo "APK signed and verified ($(stat -c%s "$out") bytes, signer $pin)"
