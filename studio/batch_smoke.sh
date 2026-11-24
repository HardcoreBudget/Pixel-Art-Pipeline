#!/bin/bash
# Runs one op list through the plugin's BatchRunner in batch mode, politely: waits for any matrix check, takes the shared lock.
set -uo pipefail
OPS="$(realpath "$1")"; RES="$(realpath -m "$2")"
UNITY="${UNITY:-Unity}"
PROJECT="${PAS_STUDIO_PROJECT:-./PAS-Studio}"
while ps -eo args | grep -v grep | grep -q PasMatrixCheck; do echo "$(date +%T) waiting for the matrix check"; sleep 60; done
mkdir -p /tmp/u
TMPDIR=/tmp/u DISPLAY=:1 flock -w 7200 /tmp/moonmolt-unity.lock \
  "$UNITY" -batchmode -quit -projectPath "$PROJECT" \
  -executeMethod PixelArtStudio.Editor.Scripting.BatchRunner.Run -pasOps "$OPS" -pasResult "$RES" \
  -logFile "$PROJECT/StudioRenders/batch.log"
code=$?
echo "BATCH_EXIT $code"; exit $code
