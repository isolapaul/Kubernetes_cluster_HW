#!/bin/sh
set -eu

if ! command -v helm >/dev/null 2>&1; then
    echo "A Helm nincs telepítve." >&2
    exit 1
fi

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
helm upgrade --install webapp "$SCRIPT_DIR/helm/webapp" --namespace av8d4j --create-namespace "$@"
helm status webapp --namespace av8d4j
