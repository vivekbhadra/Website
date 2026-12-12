#!/usr/bin/env bash
# Usage: tools/cpp-questions/validate-practice.sh plugins/practice/<slug>.json
# Validates a Learn by Practice topic file with the plugin's own importer (PHP 7.4
# in Docker), checks it against the other topic files, and checks that every
# question already committed in git is still byte-identical (published questions
# must never change; add new ones with an "extends" batch).
set -euo pipefail
repo="$(cd "$(dirname "$0")/../.." && pwd)"
new="$(realpath "$1")"
docker run --rm -e NEW_NAME="$(basename "$new")" \
  -v "$repo/plugins/src/techfortalk-learn-by-practice":/plugin:ro -v "$repo/plugins/practice":/banks:ro \
  -v "$new":/new.json:ro -v "$repo/tools/cpp-questions/validate-practice.php":/v.php:ro php:7.4-cli php /v.php
rel="${new#"$repo"/}"
if git -C "$repo" cat-file -e "HEAD:$rel" 2>/dev/null; then
  git -C "$repo" show "HEAD:$rel" | python3 -I -c '
import json, sys
old = json.load(sys.stdin); new = json.load(open(sys.argv[1]))
now = {q["id"]: q for q in new["questions"]}
changed = [q["id"] for q in old["questions"] if now.get(q["id"]) != q]
if old["topic"]["slug"] != new["topic"]["slug"]: changed.append("topic slug")
if changed: sys.exit("FAILED: published questions changed or missing: " + ", ".join(changed))
print("OK: all %d committed questions are unchanged; %d new" % (len(old["questions"]), len(new["questions"]) - len(old["questions"])))
' "$new"
else
  echo "OK: not committed yet, so there are no published questions to compare"
fi
