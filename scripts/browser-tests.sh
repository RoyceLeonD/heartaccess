#!/usr/bin/env bash
# Exercise the exact contents of the checksummed archive over loopback.
set -euo pipefail
site=${HEARTACCESS_TEST_SITE:-build/test-site}
test -s "$site/data/manifest.json"
base=http://127.0.0.1:8000/
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$site" >build/http.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
curl -fsS --retry 8 --retry-connrefused "$base" -o /dev/null
kill -0 "$server"
for suite in "${@:?Specify at least one browser suite}"; do
  node "tests/$suite.mjs" "$base" "$site"
done
