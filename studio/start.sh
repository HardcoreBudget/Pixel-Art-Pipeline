#!/bin/bash
# Brings the studio up for one character and prints the page link to give the person:
#   studio/start.sh ./PAS-Studio/Assets/Characters/Showcase_mech
# The studio editor (PAS-Studio, on its own virtual display if Xvfb is available so no window lands on the desktop)
# starts only when its bridge does not answer; the server restarts only when it serves another character. A status line
# at least every 30 s while waiting, so agent watchdogs never see a silent wait.
set -uo pipefail
CHAR="$(cd "$1" && pwd)"; NAME="$(basename "$CHAR")"
PORT="${STUDIO_PORT:-8780}"; BRIDGE="${PAS_STUDIO_PORT:-8765}"; DNUM="${STUDIO_DISPLAY:-95}"
UNITY="${UNITY:-Unity}"
PROJECT="${PAS_STUDIO_PROJECT:-$(cd "$CHAR/../../.." && pwd)}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p /tmp/u
if ! curl -s -m3 "127.0.0.1:$BRIDGE/health" >/dev/null; then
  if command -v Xvfb >/dev/null 2>&1 && ! ps -o args= -C Xvfb | grep -q "^Xvfb :$DNUM "; then
    nohup Xvfb ":$DNUM" -screen 0 1600x1000x24 >/tmp/u/xvfb_$DNUM.log 2>&1 &
    sleep 2
  fi
  if ! ps -o args= -C Unity | grep -q -- "-projectPath $PROJECT "; then
    echo "STUDIO starting the studio editor (a first start can take several minutes)"
    DISPLAY=":$DNUM" TMPDIR=/tmp/u nohup "$UNITY" -projectPath "$PROJECT" -logFile "$PROJECT/StudioRenders/editor.log" >/dev/null 2>&1 &
  fi
  for i in $(seq 1 60); do                       # up to 15 minutes
    curl -s -m3 "127.0.0.1:$BRIDGE/health" >/dev/null && break
    [ $((i % 2)) -eq 0 ] && echo "STUDIO waiting for the editor's bridge ($((i * 15)) s)"
    sleep 15
  done
  curl -s -m3 "127.0.0.1:$BRIDGE/health" >/dev/null || { echo "STUDIO_FAILED the editor's bridge did not answer; see $PROJECT/StudioRenders/editor.log"; exit 1; }
fi
SERVING="$(curl -s -m3 "127.0.0.1:$PORT/api/info" | python3 -c 'import json,sys; print(json.load(sys.stdin)["name"])' 2>/dev/null || true)"
if [ "$SERVING" != "$NAME" ]; then
  PID="$(ss -ltnp 2>/dev/null | grep ":$PORT " | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)"
  [ -n "$PID" ] && kill "$PID" && sleep 1
  (cd "$HERE" && nohup python3 -m studio.server --character "$CHAR" --port "$PORT" >"/tmp/u/studio_server_$PORT.log" 2>&1 &)
  for i in $(seq 1 20); do curl -s -m2 "127.0.0.1:$PORT/api/info" >/dev/null && break; sleep 1; done
fi
curl -s -m3 "127.0.0.1:$PORT/api/info" >/dev/null || { echo "STUDIO_FAILED the server did not start; see /tmp/u/studio_server_$PORT.log"; exit 1; }
echo "STUDIO_PAGE http://127.0.0.1:$PORT  ($NAME)"
