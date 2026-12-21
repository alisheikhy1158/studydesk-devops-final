# Shared settings, sourced by the other scripts.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
NS=studydesk

app_url() { echo "${APP_URL:-http://$(minikube ip):30080}"; }
step() { printf '\n==> %s\n' "$*"; }

# Requests the app 5 times a second in the background and records each status code.
start_probe() {
    PROBE_LOG=$(mktemp)
    local url; url="$(app_url)/login"
    ( while true; do
        curl -s -o /dev/null -m 5 -w '%{http_code}\n' "$url" >> "$PROBE_LOG" || true
        sleep 0.2
      done ) &
    PROBE_PID=$!
    trap 'kill $PROBE_PID 2>/dev/null || true' EXIT
}

# Stops the probe and prints how many requests failed. Returns 1 if any did.
stop_probe() {
    kill "$PROBE_PID" 2>/dev/null || true
    wait "$PROBE_PID" 2>/dev/null || true
    local total ok
    total=$(wc -l < "$PROBE_LOG"); ok=$(grep -c '^200$' "$PROBE_LOG" || true)
    echo "Availability: $ok of $total requests returned HTTP 200"
    [ "$total" -gt 0 ] && [ "$ok" -eq "$total" ]
}
