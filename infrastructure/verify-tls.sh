#!/usr/bin/env bash
# Run only against your owned, publicly deployed portfolio host.
set -euo pipefail
host="${1:?Usage: verify-tls.sh owned-hostname}"
[[ "$host" =~ ^[a-zA-Z0-9]([a-zA-Z0-9.-]*[a-zA-Z0-9])?$ ]] || { echo 'Invalid hostname' >&2; exit 1; }
command -v openssl >/dev/null; command -v curl >/dev/null; command -v timeout >/dev/null
openssl list -kem-algorithms 2>/dev/null | grep -q X25519MLKEM768 || { echo 'Use an OpenSSL build with X25519MLKEM768 support (e.g. OpenSSL 3.5+).' >&2; exit 1; }
# Forcing only the hybrid group tests actual selection, not merely the presence of TLS 1.3.
echo "=== Hybrid PQ TLS 1.3 certificate and negotiated group ==="
output=$(timeout 20 openssl s_client -connect "$host:443" -servername "$host" -verify_hostname "$host" -verify_return_error -tls1_3 -groups X25519MLKEM768 -brief </dev/null 2>&1)
printf '%s\n' "$output"
grep -q 'TLSv1.3' <<<"$output"
grep -q 'X25519MLKEM768' <<<"$output"
grep -q 'Verification: OK' <<<"$output"
for version in tls1_2 tls1_1 tls1; do
  echo "=== Reject SSL/TLS legacy version $version ==="
  set +e
  result=$(timeout 15 openssl s_client -connect "$host:443" -servername "$host" "-$version" -cipher 'ALL:@SECLEVEL=0' -brief </dev/null 2>&1)
  status=$?
  set -e
  if grep -q 'CONNECTION ESTABLISHED' <<<"$result"; then echo "Unexpected legacy handshake: $version" >&2; exit 1; fi
  if [[ "$status" -eq 124 || "$status" -eq 0 ]] || ! grep -Eqi 'alert protocol version|unsupported protocol|handshake failure' <<<"$result"; then
    printf 'Inconclusive legacy probe %s: %s\n' "$version" "$result" >&2; exit 1
  fi
done
echo "=== Security headers over HTTPS ==="
headers=$(curl -fsSI --max-time 20 --tlsv1.3 "https://$host/")
printf '%s\n' "$headers"
grep -qi '^strict-transport-security:.*max-age=31536000' <<<"$headers"
grep -qi '^content-security-policy:' <<<"$headers"
grep -qi '^x-content-type-options: nosniff' <<<"$headers"
grep -qi '^x-frame-options: DENY' <<<"$headers"
echo "Local checks succeeded. Independently run the public Qualys SSL Labs test:"
printf 'https://www.ssllabs.com/ssltest/analyze.html?d=%s\n' "$host"
echo 'This verifies the public TLS edge only, not origin or internal PQ negotiation.'
