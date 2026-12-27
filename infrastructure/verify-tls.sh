#!/usr/bin/env bash
# Run directly against your owned public edge. TLS interception/proxy is not evidence.
set -euo pipefail
host="${1:?Usage: verify-tls.sh owned-hostname}"
[[ "$host" =~ ^[a-zA-Z0-9]([a-zA-Z0-9.-]*[a-zA-Z0-9])?$ ]] || { echo 'Invalid hostname' >&2; exit 1; }
command -v openssl >/dev/null; command -v curl >/dev/null; command -v timeout >/dev/null
openssl list -kem-algorithms 2>/dev/null | grep -q X25519MLKEM768 || { echo 'Use OpenSSL 3.5+ with X25519MLKEM768 support.' >&2; exit 1; }
base=(-connect "$host:443" -servername "$host" -verify_hostname "$host" -verify_return_error)
echo "=== TLS 1.3 hybrid and TLS 1.2 compatibility ==="
output=$(timeout 20 openssl s_client "${base[@]}" -tls1_3 -groups X25519MLKEM768 -brief </dev/null 2>&1)
printf '%s\n' "$output"
grep -q 'TLSv1.3' <<<"$output"
grep -q 'X25519MLKEM768' <<<"$output"
grep -q 'Verification: OK' <<<"$output"
output=$(timeout 20 openssl s_client "${base[@]}" -tls1_2 -brief </dev/null 2>&1)
printf '%s\n' "$output"
grep -q 'TLSv1.2' <<<"$output"
grep -q 'Verification: OK' <<<"$output"
for version in tls1_1 tls1; do
  echo "=== Reject obsolete version $version ==="
  set +e
  result=$(timeout 15 openssl s_client -connect "$host:443" -servername "$host" "-$version" -cipher 'ALL:@SECLEVEL=0' -brief </dev/null 2>&1)
  status=$?
  set -e
  if grep -q 'CONNECTION ESTABLISHED' <<<"$result"; then echo "Unexpected legacy handshake: $version" >&2; exit 1; fi
  if [[ "$status" -eq 124 || "$status" -eq 0 ]] || ! grep -Eqi 'alert protocol version|unsupported protocol|handshake failure' <<<"$result"; then
    printf 'Inconclusive legacy probe %s: %s\n' "$version" "$result" >&2; exit 1
  fi
done
echo "=== SNI-only custom hostname verification ==="
set +e
sni=$(timeout 15 openssl s_client -connect "$host:443" -noservername -verify_hostname "$host" -verify_return_error -tls1_3 -brief </dev/null 2>&1)
code=$?
set -e
if [[ "$code" == 0 ]] && grep -q 'Verification: OK' <<<"$sni"; then
  echo 'Unexpected valid custom-domain certificate without SNI' >&2; exit 1
fi
if [[ "$code" == 124 ]] || ! grep -Eqi 'hostname mismatch|alert handshake failure|alert unrecognized name|alert protocol version' <<<"$sni"; then
  echo "No-SNI probe inconclusive: $sni" >&2; exit 1
fi
echo 'Custom hostname cannot be verified without SNI (default-edge certificate or TLS rejection).'
echo "=== Direct HTTPS headers and HTTP redirect ==="
headers=$(curl --noproxy '*' -fsSI --max-time 20 --tlsv1.3 "https://$host/")
printf '%s\n' "$headers"
grep -qi '^strict-transport-security:.*max-age=' <<<"$headers"
grep -qi '^content-security-policy:' <<<"$headers"
grep -qi '^x-content-type-options: nosniff' <<<"$headers"
grep -qi '^x-frame-options: DENY' <<<"$headers"
redirect=$(curl --noproxy '*' -sSI --max-time 20 "http://$host/")
grep -qi "^location: https://$host/" <<<"$redirect"
echo "=== HTTP/3 (QUIC) ==="
if curl -V | grep -q HTTP3; then
  version=$(curl --noproxy '*' --http3-only -fsS -o /dev/null -w '%{http_version}' --max-time 20 "https://$host/")
  [[ "$version" == 3 ]] || { echo 'HTTP/3 negotiation failed'; exit 1; }
  echo 'HTTP/3 negotiated'
elif openssl s_client -help 2>&1 | grep -q -- '-quic'; then
  # OpenSSL can verify a QUIC/TLS handshake and h3 ALPN but is not an HTTP/3
  # client. Never equate handshake success with an HTTP request/response.
  quic=$(timeout 20 openssl s_client "${base[@]}" -quic -alpn h3 </dev/null 2>&1 || true)
  if grep -q 'ALPN protocol: h3' <<<"$quic" && grep -q 'Verify return code: 0 (ok)' <<<"$quic"; then
    echo 'QUIC/TLS handshake with h3 ALPN and certificate verification observed; HTTP/3 request not tested.'
  else
    echo 'QUIC/TLS fallback handshake inconclusive on this runner; HTTP/3 request not tested.'
  fi
  grep -i '^alt-svc:' <<<"$headers" || true
else
  echo 'HTTP/3 client and OpenSSL QUIC unavailable; Alt-Svc advertisement is not a QUIC handshake.'
  grep -i '^alt-svc:' <<<"$headers" || true
fi
# Session ticket contains secrets. Keep it in a private temp directory; never
# print the raw OpenSSL handshake or session file to CI logs or artifacts.
umask 077
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
echo "=== Certificate OCSP status and TLS 1.3 resumption evidence ==="
printf 'GET / HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n' "$host" >"$dir/request"
timeout 20 openssl s_client "${base[@]}" -tls1_3 -status -showcerts -sess_out "$dir/session" -ign_eof <"$dir/request" >"$dir/handshake" 2>&1 || true
grep -Ei 'OCSP response:|OCSP Response Status:|Cert Status:' "$dir/handshake" || echo 'OCSP status unavailable in probe'
if openssl x509 -in "$dir/handshake" -noout -ext tlsfeature >"$dir/tlsfeature" 2>/dev/null && grep -q 'status_request' "$dir/tlsfeature"; then
  echo 'Certificate contains TLS Feature status_request (Must-Staple).'
else
  echo 'Must-Staple extension not observed; stapling alone is different.'
fi
if [[ -s "$dir/session" ]]; then
  echo 'TLS 1.3 session ticket observed.'
  # A ticket is not evidence of 0-RTT. Report advertised max early-data bytes;
  # do not send replayable early data against the application.
  openssl sess_id -in "$dir/session" -noout -text | grep 'Max Early Data' || echo 'Early data limit unavailable'
  timeout 20 openssl s_client "${base[@]}" -tls1_3 -sess_in "$dir/session" -ign_eof <"$dir/request" >"$dir/resume" 2>&1 || true
  if grep -q 'Reused, TLSv1.3' "$dir/resume"; then echo 'TLS 1.3 session resumption observed.'
  else echo 'TLS 1.3 resumption not observed in this edge sample (not a configurable failure).'; fi
else
  echo 'Ticket not observed in this sample; provider-managed resumption not verified.'
fi
echo "=== TLS 1.2 stateful session-ID resumption, tickets disabled ==="
# One bounded read-only request and at most one reconnect. A session file may
# contain secrets; keep it private and never log the identifier or master key.
timeout 20 openssl s_client "${base[@]}" -tls1_2 -no_ticket -sess_out "$dir/session-id" -ign_eof <"$dir/request" >"$dir/id-handshake" 2>&1 || true
if [[ -s "$dir/session-id" ]] && openssl sess_id -in "$dir/session-id" -noout -text | grep -Eq 'Session-ID: [0-9A-Fa-f]+'; then
  echo 'TLS 1.2 nonempty session ID observed with ticket negotiation disabled.'
  timeout 20 openssl s_client "${base[@]}" -tls1_2 -no_ticket -sess_in "$dir/session-id" -ign_eof <"$dir/request" >"$dir/id-resume" 2>&1 || true
  if grep -q 'Reused, TLSv1.2' "$dir/id-resume"; then
    echo 'TLS 1.2 session-ID resumption observed (stateful cache path, not a session ticket).'
  else
    echo 'TLS 1.2 session-ID resumption not observed in one reconnect; edge-local cache or service limits unknown.'
  fi
else
  echo 'TLS 1.2 nonempty session ID not observed with tickets disabled; stateful cache not verified.'
fi
# RFC 5746 secure-renegotiation signaling is not permission to initiate
# renegotiation; CloudFront intentionally refuses it. Do not attempt any.
grep -E '^Secure Renegotiation (IS|IS NOT) supported' "$dir/id-handshake" || true
echo 'CloudFront does not support client-initiated renegotiation; no renegotiation attempted.'
echo "=== Modern ALPN negotiation ==="
for proto in h2 http/1.1; do
  result=$(timeout 20 openssl s_client "${base[@]}" -tls1_2 -alpn "$proto" </dev/null 2>&1 || true)
  if grep -Fxq "ALPN protocol: $proto" <<<"$result" && grep -q 'Verify return code: 0 (ok)' <<<"$result"; then
    echo "TLS 1.2 ALPN $proto negotiated and certificate verified."
  else
    echo "ALPN $proto was not verified." >&2; exit 1
  fi
done
echo "=== Optional legacy NPN-only sample ==="
if openssl s_client -help 2>&1 | grep -q -- '-nextprotoneg'; then
  # No ALPN offer in this sample: NPN alone, same verified TLS 1.2 minimum.
  npn=$(timeout 20 openssl s_client "${base[@]}" -tls1_2 -nextprotoneg 'h2,http/1.1' </dev/null 2>&1 || true)
  if grep -Eq '^Next protocol:.*(h2|http/1\.1)' <<<"$npn" && grep -q 'Verify return code: 0 (ok)' <<<"$npn"; then
    echo 'Legacy NPN-only negotiation observed in this edge sample.'
  elif grep -q 'Verify return code: 0 (ok)' <<<"$npn"; then
    echo 'NPN-only handshake completed, but no NPN protocol selected; ALPN is the supported modern mechanism.'
  else
    echo 'NPN-only probe inconclusive; no legacy protocol support asserted.'
  fi
else
  echo 'OpenSSL build lacks the NPN option; no NPN claim.'
fi
echo "Independent SSL Labs test: https://www.ssllabs.com/ssltest/analyze.html?d=$host"
echo 'Verified public-edge checks only; no origin, certificate-signature PQ or SSL Labs grade assertion.'
