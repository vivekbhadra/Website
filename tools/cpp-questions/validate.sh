#!/usr/bin/env bash
# Usage: tools/cpp-questions/validate.sh plugins/questions/cpp-questions-tft-XXXX-YYYY.json
# Validates with the plugin's PHP validator (PHP 7.4 in Docker).
set -euo pipefail
repo="$(cd "$(dirname "$0")/../.." && pwd)"
new="$(realpath "$1")"
zip="$(ls -1 "$repo"/plugins/techfortalk-daily-cpp-stepped-v*.zip | sort -V | tail -1)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
python3 -I -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$zip" "$tmp"
docker run --rm -e NEW_NAME="$(basename "$new")" -v "$tmp/techfortalk-daily-cpp-stepped":/plugin:ro -v "$repo/plugins/questions":/banks:ro \
  -v "$new":/new.json:ro -v "$repo/tools/cpp-questions/validate.php":/v.php:ro php:7.4-cli php /v.php
