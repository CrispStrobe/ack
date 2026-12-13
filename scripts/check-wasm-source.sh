#!/usr/bin/env bash
# A reusable workflow inherits the caller's event, including its version tag.
set -euo pipefail
revision=$(git rev-parse HEAD)
if [[ -n "${REQUESTED_REVISION:-}" ]]; then
    # release.yml checks the version and ancestry for publishing. Its dry
    # runs can also qualify a candidate commit outside main.
    if [[ "$revision" != "$REQUESTED_REVISION" ]]; then
        echo "Wasm checkout $revision differs from requested revision $REQUESTED_REVISION" >&2
        exit 1
    fi
else
    git merge-base --is-ancestor HEAD origin/main
    if [[ "$GITHUB_REF_TYPE" == tag && "$GITHUB_REF_NAME" != "brickwright-wasm-$revision" ]]; then
        echo 'The Wasm release tag must include the complete ACK source revision.' >&2
        exit 1
    fi
fi
