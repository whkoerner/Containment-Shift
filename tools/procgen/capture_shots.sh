#!/usr/bin/env bash
# Runs the ProcGen demo player under a virtual display with a window manager and captures screenshots.
# Strict: any player timeout, non-zero exit, missing PNG or blank PNG makes this script exit non-zero.
# Usage: capture_shots.sh <player> <out-dir> [shots-per-archetype]
set -u
PLAYER="$1"; OUT="$2"; SHOTS="${3:-4}"
ARCHETYPES="pump_annex research_wing deep_plant"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
# Writable HOME so the player can create its PlayerPrefs folder (the Unity container leaves ~/.config unusable).
export HOME="$(mktemp -d)"
export XDG_CONFIG_HOME="$HOME/.config"; mkdir -p "$XDG_CONFIG_HOME"
export LIBGL_ALWAYS_SOFTWARE=1
fail=0
{
  echo "player: $(ls -la "$PLAYER")"
  echo "HOME=$HOME"; echo "ldd missing:"; ldd "$PLAYER" 2>&1 | grep -i "not found" || echo "  none"
} > "$OUT/environment.txt"
for a in $ARCHETYPES; do
  echo "== $a =="
  timeout 240 xvfb-run -a -s '-screen 0 1600x900x24 +extension GLX' bash -e -c '
    openbox --sm-disable >"$0/$1.openbox.log" 2>&1 &
    wm=$!
    trap "kill $wm 2>/dev/null || true" EXIT
    for i in {1..30}; do xprop -root _NET_SUPPORTING_WM_CHECK 2>/dev/null | grep -q "window id #" && break; sleep .2; done
    timeout 150 "$2" -screen-fullscreen 0 -screen-width 1600 -screen-height 900 -logFile "$0/$1.log" \
      -pgMaster 1 -pgArchetype "$1" -pgFacility 0 -pgShots '"$SHOTS"' -pgShotDir "$0" >"$0/$1.stdout.txt" 2>&1
  ' "$OUT" "$a" "$PLAYER"
  code=$?
  echo "$a exit=$code" | tee -a "$OUT/exit-codes.txt"
  if [ "$code" -ne 0 ]; then echo "::error title=Demo $a::player exit code $code (124 = timeout)"; fail=1; fi
  n=$(ls "$OUT/${a}_"*.png 2>/dev/null | wc -l)
  if [ "$n" -lt "$SHOTS" ]; then echo "::error title=Demo $a::expected $SHOTS PNGs, found $n"; fail=1; fi
  for f in "$OUT/${a}_"*.png; do
    [ -f "$f" ] || continue
    colors=$(identify -format %k "$f" 2>/dev/null || echo 0); size=$(stat -c %s "$f")
    echo "$(basename "$f") bytes=$size colors=$colors" | tee -a "$OUT/png-check.txt"
    if [ "$size" -lt 5000 ] || [ "${colors:-0}" -lt 8 ]; then echo "::error title=Demo $a::$(basename "$f") looks blank (bytes=$size colors=$colors)"; fail=1; fi
  done
  grep -h "\[ProcGen\]" "$OUT/$a.log" 2>/dev/null | head -8 | while read -r l; do echo "::notice title=Demo $a log::$l"; done
  [ -f "$OUT/$a.log" ] || echo "::error title=Demo $a::no player log written"
done
ls -la "$OUT"
exit $fail
