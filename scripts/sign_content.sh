#!/usr/bin/env bash
# Sign the Android content pack (in-game updates without reinstalling the app).
#
#   sign_content.sh <pack.pck> <version_code> <shell> <signature_out> [dry_run_public_key_out]
#
# Signature: RSA-3072, PKCS#1 v1.5 over SHA-256 of the exact text that the game
# (scripts/boot/content_boot.gd in the source) and updates/build_manifest.py verify:
#   LOOT-LAUNCH-CONTENT-V1\n<version_code>\n<shell>\n<size>\n<sha256>\n
# Key: CONTENT_KEY (PEM private key from environment "release"). Without it (dry run)
# a throw-away key is made here and its public half written to the 5th argument.
# The key only lives in a private temp dir that is always deleted; nothing secret is printed.
set -euo pipefail
umask 077
pack="${1:?pack}"; code="${2:?version code}"; shell="${3:?shell}"; out="${4:?signature out}"; pubout="${5:-}"
[[ "$code" =~ ^[0-9]{6,10}$ ]] || { echo "bad version code"; exit 1; }
[[ "$shell" =~ ^[0-9a-f]{32}$ ]] || { echo "bad app shell fingerprint"; exit 1; }
[[ -s "$pack" ]] || { echo "content pack missing"; exit 1; }
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
if [[ -n "${CONTENT_KEY:-}" ]]; then
  # Secrets stored from Windows may carry a UTF-8 BOM and CRLF line ends.
  bom=$'\xef\xbb\xbf'
  key="${CONTENT_KEY#"$bom"}"
  printf '%s\n' "$key" | tr -d '\r' > "$tmp/key.pem"
else
  [[ -n "$pubout" ]] || { echo "no content key and no dry-run output - nothing signed"; exit 1; }
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out "$tmp/key.pem" 2>/dev/null
fi
openssl pkey -in "$tmp/key.pem" -noout 2>/dev/null || { echo "content key is not a valid private key - nothing signed"; exit 1; }
openssl pkey -in "$tmp/key.pem" -pubout -out "$tmp/pub.pem" 2>/dev/null
size="$(stat -c%s "$pack")"
sha="$(sha256sum "$pack" | cut -d' ' -f1)"
printf 'LOOT-LAUNCH-CONTENT-V1\n%s\n%s\n%s\n%s\n' "$code" "$shell" "$size" "$sha" > "$tmp/canonical"
openssl dgst -sha256 -sign "$tmp/key.pem" -out "$tmp/sig" "$tmp/canonical"
openssl dgst -sha256 -verify "$tmp/pub.pem" -signature "$tmp/sig" "$tmp/canonical" > /dev/null
base64 -w0 "$tmp/sig" > "$out"
if [[ -z "${CONTENT_KEY:-}" ]]; then cp "$tmp/pub.pem" "$pubout"; fi
echo "content pack $code signed ($size bytes, key $(openssl pkey -pubin -in "$tmp/pub.pem" -outform DER 2>/dev/null | sha256sum | cut -c1-16))"
