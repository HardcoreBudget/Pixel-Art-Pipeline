#!/bin/bash
# Prepares a Unity project running Pixel Art Studio for the studio platform by installing StudioBridge.
# Usage: studio/setup_studio.sh [PATH_TO_UNITY_PROJECT]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DST="${1:-${PAS_STUDIO_PROJECT:-./PAS-Studio}}"
mkdir -p "$DST/Assets/StudioBridge" "$DST/Assets/Characters" "$DST/StudioRenders"
cp "$HERE/unity/StudioBridge/"*.cs "$HERE/unity/StudioBridge/"*.asmdef "$DST/Assets/StudioBridge/" 2>/dev/null || true
echo "STUDIO_READY $DST"
