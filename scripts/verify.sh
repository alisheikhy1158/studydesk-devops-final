#!/bin/bash
# Smoke test: signs up, signs in and stores a task through the deployed app.
source "$(dirname "$0")/common.sh"
URL=$(app_url); JAR=$(mktemp); USER="smoke-$(date +%s)"
trap 'rm -f "$JAR"' EXIT

step "Readiness of all services at $URL"
for _ in $(seq 1 30); do curl -fs -m 10 "$URL/ready" && break; sleep 3; done
echo
curl -fs "$URL/ready" >/dev/null

step "User workflow"
curl -fs -o /dev/null -d "username=$USER&password=smoke-pass" "$URL/register"
curl -fs -o /dev/null -c "$JAR" -d "username=$USER&password=smoke-pass" "$URL/login"
curl -fs -o /dev/null -b "$JAR" -d "title=Smoke test task&course=PDC" "$URL/tasks"
PAGE=$(curl -fs -b "$JAR" "$URL/")
grep -q "Smoke test task" <<< "$PAGE"
echo "Register, sign in, add and read a task: OK"
echo "Version served: $(grep -o 'id="version">[^<]*' <<< "$PAGE" | cut -d'>' -f2)"
