#!/usr/bin/env bash
set -euo pipefail
exe=build/Field/Field.x86_64
chmod +x "$exe"
mkdir -p field-logs
play() {
  local log="$PWD/field-logs/$1.log"
  shift
  local code=0
  timeout 90 "$exe" -batchmode -nographics -fieldSmoke -logFile "$log" "$@" || code=$?
  grep -E 'FIELD|Exception|Error|rejected' "$log" | tail -18 | while read -r line; do echo "::notice title=Field::$line"; done || true
  test "$code" = 0 && grep -Eq 'FIELD (HOST|PEER) PASS' "$log"
}
play solo -restart
play timeout -fieldTimeout
play host -four -repair & host=$!
sleep 4
peers=()
play peer1 -peer -cycle & peers+=($!)
sleep 4
for i in 2 3; do play "peer$i" -peer & peers+=($!); sleep 1; done
result=0
for p in "$host" "${peers[@]}"; do wait "$p" || result=1; done
grep -q 'FIELD rejoined' field-logs/peer1.log || result=1
exit "$result"
