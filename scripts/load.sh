# Load-generation helpers, sourced by the two load scripts.
LOCUST_IMAGE=locustio/locust:2.32.4
mkdir -p results

# Appends replica counts and CPU to a CSV every 5 seconds until stopped.
start_recorder() {
    local out=$1
    echo "time,web_cpu_percent,web_replicas,task_cpu_percent,task_replicas" > "$out"
    cpu() { kubectl -n $NS get hpa "$1" -o jsonpath='{.status.currentMetrics[0].resource.current.averageUtilization}' 2>/dev/null || true; }
    ready() { kubectl -n $NS get deployment "$1" -o jsonpath='{.status.readyReplicas}'; }
    ( while true; do
        echo "$(date +%T),$(cpu web),$(ready web),$(cpu task-service),$(ready task-service)" | tee -a "$out"
        sleep 5
      done ) &
    RECORDER_PID=$!
    trap 'kill $RECORDER_PID 2>/dev/null || true' EXIT
}
stop_recorder() { kill "$RECORDER_PID" 2>/dev/null || true; wait "$RECORDER_PID" 2>/dev/null || true; }

# run_locust <result-name> [locust options...]
run_locust() {
    local name=$1; shift
    # Exit code 1 only means some requests failed; the numbers are still the result we want.
    docker run --rm --name "studydesk-locust" --network "${LOCUST_NETWORK:-host}" \
        --user "$(id -u):$(id -g)" -e HOME=/tmp -e STAGES="${STAGES:-}" \
        -v "$PWD/loadtest:/mnt/locust:ro" -v "$PWD/results:/results" \
        $LOCUST_IMAGE -f /mnt/locust/locustfile.py --headless --only-summary \
        --host "${LOCUST_HOST:-$(app_url)}" --csv "/results/$name" --html "/results/$name.html" \
        "$@" || echo "Locust reported failed requests; see results/$name.html"
    [ -s "results/${name}_stats.csv" ]
}

# Prints one table row from a Locust result: users, req/s, median, p95, failures.
summary() {
    python3 - "$1" "results/$2_stats.csv" <<'PY'
import csv, sys
row = [r for r in csv.DictReader(open(sys.argv[2])) if r["Name"] == "Aggregated"][0]
print(f'{sys.argv[1]:<22}{float(row["Requests/s"]):>9.1f}{float(row["50%"]):>11.0f}'
      f'{float(row["95%"]):>9.0f}{int(row["Failure Count"]):>10}')
PY
}
