#!/usr/bin/env bash
# Use the same staging directory and checks for PR snapshots and releases.
set -euo pipefail
host=${1:?expected darwin-arm64 or darwin-x86_64}
revision=$(git rev-parse HEAD)
version=${2:-$revision}
case "$host" in
    darwin-arm64|darwin-x86_64) ;;
    *) echo "Unsupported macOS SDK host $host" >&2; exit 1 ;;
esac
if [[ "$(uname -s)" != Darwin || "$host" != "darwin-$(uname -m)" ]]; then
    echo "A native $host runner is required" >&2
    exit 1
fi
python3 scripts/package-release.py --staging .obj/staging --host "$host" --version "$version"
manifest=".obj/release/ack-$version-$host.manifest.json"
python3 scripts/verify-native-package.py --manifest "$manifest" --revision "$revision" --host "$host"
python3 scripts/check-relocated-package.py --staging .obj/staging --manifest "$manifest"
