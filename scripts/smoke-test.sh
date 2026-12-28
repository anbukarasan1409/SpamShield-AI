#!/usr/bin/env bash
# Check a running Compose stack from the outside: page, API, worker, database and detection.
# Usage: docker compose up --build --detach --wait && scripts/smoke-test.sh
set -euo pipefail

web="http://localhost:${WEB_PORT:-3000}"
api="$web/api/v1"

echo "Building the demo model"
docker compose run --rm --no-deps api python -m spamshield.detection.demo_model --force >/dev/null

echo "Waiting until every service is running"
for _ in $(seq 1 60); do
  ready=$(curl --silent "$api/system/ready" || true)
  [[ $ready == *'"data":{"status":"ok"'* ]] && break
  sleep 1
done
if [[ $ready != *'"data":{"status":"ok"'* ]]; then
  echo "Not every service is running: $ready" >&2
  exit 1
fi

echo "Loading the page"
curl --silent --fail "$web/" | grep --quiet "SpamShield AI"

echo "Analysing a message"
result=$(curl --silent --fail --header "Content-Type: application/json" \
  --data '{"text": "URGENT! Verify now at chase-verify.xyz/login"}' "$api/detections")
for expected in '"classification":"spam"' '"text":"chase-verify.xyz/login","flagged":true' '"is_demo":true'; do
  if [[ $result != *"$expected"* ]]; then
    echo "Expected $expected in: $result" >&2
    exit 1
  fi
done

echo "All checks passed"
