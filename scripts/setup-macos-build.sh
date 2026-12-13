#!/usr/bin/env bash
# Keep Intel dependencies on the bottle snapshot shipped by the runner image.
# Provenance: actions/runner-images, macos-15/20261207.0896,
# images/macos/scripts/build/install-homebrew.sh and scripts/helpers/utils.sh.
set -euo pipefail

if [[ "$(uname -s)" != Darwin || $# -eq 0 ]]; then
    echo "Usage (on macOS): bash scripts/setup-macos-build.sh formula ..." >&2
    exit 1
fi

export HOMEBREW_NO_AUTO_UPDATE=1
case "$(uname -m)" in
    x86_64)
        # Current API formulae no longer retain Intel bottles for every build
        # dependency. Use the same local core snapshot as the image builder.
        export HOMEBREW_NO_INSTALL_FROM_API=1
        snapshot=9e0071fca71f307d466b49e932a3a418931b1543
        core="$(brew --repository homebrew/core)"
        revision="$(git -C "$core" rev-parse HEAD 2>/dev/null)" || {
            echo "Missing Intel Homebrew core snapshot at $core; review the runner image." >&2
            exit 1
        }
        if [[ "$revision" != "$snapshot" ]]; then
            echo "Unexpected Intel Homebrew core revision $revision; expected $snapshot." >&2
            echo "Review the runner image before changing the dependency snapshot." >&2
            exit 1
        fi
        printf 'Using Intel Homebrew core snapshot %s\n' "$revision"
        ;;
    arm64)
        # Apple Silicon continues to use the formula API and its own bottles.
        unset HOMEBREW_NO_INSTALL_FROM_API
        ;;
    *)
        echo "Unsupported macOS build architecture: $(uname -m)" >&2
        exit 1
        ;;
esac

brew install "$@"
brew list --versions "$@"
