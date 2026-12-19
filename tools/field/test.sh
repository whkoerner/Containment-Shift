#!/usr/bin/env bash
set -euo pipefail
exe=build/Field/Field.x86_64
chmod +x "$exe"
mkdir -p field-logs
play() {
  local scenario="$1"
  local log="$PWD/field-logs/$scenario.log"
  shift
  local code=0
  timeout 90 "$exe" -batchmode -nographics -fieldSmoke -logFile "$log" "$@" || code=$?
  echo "::group::Field smoke $scenario (exit $code)"
  grep -E '^(FIELD|.*Exception: FIELD|Error|.*rejected)' "$log" | tail -25 || true
  echo "::endgroup::"
  if [[ "$code" -eq 0 ]] && grep -Eq 'FIELD (HOST|PEER) PASS' "$log"; then
    echo "::notice title=Field smoke::$scenario passed"
    return 0
  fi
  local details
  details="$(grep -E '^(FIELD|.*Exception: FIELD)' "$log" | tail -6 | paste -sd '|' - || true)"
  echo "::error title=Field smoke::$scenario exited $code. $details"
  return 1
}
play solo -solo -restart
play timeout -fieldTimeout
play host -four -repair -restart & host=$!
sleep 4
peers=()
play peer1 -peer -cycle & peers+=($!)
sleep 4
for i in 2 3; do play "peer$i" -peer & peers+=($!); sleep 1; done
result=0
for p in "$host" "${peers[@]}"; do wait "$p" || result=1; done
grep -q 'FIELD rejoined' field-logs/peer1.log || result=1
exit "$result"
