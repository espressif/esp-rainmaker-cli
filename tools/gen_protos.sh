#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2020-2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: Apache-2.0
#
# Regenerate every *_pb2.py from its .proto, then rewrite the generated
# top-level imports (such as "import sec0_pb2" or "import constants_pb2") to
# package-relative imports so the modules load as part of rmaker_tools without
# sys.path manipulation or _load_source hacks.
#
# Usage (from the repository root):
#   tools/gen_protos.sh
#
# Requires protoc in PATH (Protobuf 5.29+ recommended; matches requirements.txt).

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if ! command -v protoc >/dev/null 2>&1; then
    echo "error: protoc not found in PATH" >&2
    exit 1
fi

PROTOCOMM_PROTO="$ROOT/rmaker_tools/rmaker_prov/protocomm/proto"
PROTOCOMM_OUT="$ROOT/rmaker_tools/rmaker_prov/protocomm/python"
WIFI_PROTO="$ROOT/rmaker_tools/rmaker_prov/wifi_provisioning/proto"
WIFI_OUT="$ROOT/rmaker_tools/rmaker_prov/wifi_provisioning/python"
CONFIG_DIR="$ROOT/rmaker_tools/rmaker_prov/config"
LOCAL_CTRL="$ROOT/rmaker_tools/rmaker_local_ctrl"

# Portable in-place sed (works with both GNU sed and macOS BSD sed).
sed_inplace() {
    local expr="$1"
    local file="$2"
    sed -E "$expr" "$file" > "$file.tmp"
    mv "$file.tmp" "$file"
}

# import NAME_pb2 as ALIAS -> from . import NAME_pb2 as ALIAS
to_relative_import() {
    sed_inplace 's/^import ([A-Za-z0-9_]+_pb2) as ([A-Za-z0-9_]+)/from . import \1 as \2/' "$1"
}

echo "protoc $(protoc --version | awk '{print $2}')"

echo "== protocomm"
protoc --python_out="$PROTOCOMM_OUT" -I "$PROTOCOMM_PROTO" \
    constants.proto sec0.proto sec1.proto sec2.proto session.proto
for f in sec0_pb2.py sec1_pb2.py sec2_pb2.py session_pb2.py; do
    to_relative_import "$PROTOCOMM_OUT/$f"
done

echo "== wifi_provisioning"
protoc --python_out="$WIFI_OUT" \
    -I "$PROTOCOMM_PROTO" -I "$WIFI_PROTO" \
    wifi_constants.proto wifi_config.proto wifi_scan.proto wifi_ctrl.proto
for f in wifi_config_pb2.py wifi_scan_pb2.py wifi_ctrl_pb2.py; do
    to_relative_import "$WIFI_OUT/$f"
    # constants_pb2 lives in protocomm, not in this package
    sed_inplace 's/^from \. import constants_pb2 as /from ...protocomm.python import constants_pb2 as /' \
        "$WIFI_OUT/$f"
done

echo "== config"
protoc --python_out="$CONFIG_DIR" -I "$CONFIG_DIR" \
    custom_cloud_config.proto \
    esp_rmaker_user_mapping.proto \
    esp_rmaker_claim.proto \
    esp_rmaker_chal_resp.proto

echo "== local_ctrl"
protoc --python_out="$LOCAL_CTRL" \
    -I "$PROTOCOMM_PROTO" -I "$LOCAL_CTRL" \
    esp_local_ctrl.proto \
    esp_rmaker_prov_local_ctrl.proto \
    rmaker_webrtc_signal.proto
sed_inplace 's/^import constants_pb2 as /from ..rmaker_prov.protocomm.python import constants_pb2 as /' \
    "$LOCAL_CTRL/esp_local_ctrl_pb2.py"

echo "done."
echo "Generated imports under rmaker_tools use package-relative paths."
echo "Do not commit top-level 'import *_pb2' lines from a plain protoc run."
