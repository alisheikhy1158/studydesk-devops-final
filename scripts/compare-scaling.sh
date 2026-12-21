#!/bin/bash
# Same load twice: first with one fixed replica, then with autoscaling.
source "$(dirname "$0")/common.sh"; source scripts/load.sh
USERS=${USERS:-100}; DURATION=${DURATION:-120s}; WARMUP=${WARMUP:-90s}
LOAD=(--users "$USERS" --spawn-rate 5)
restore() { kubectl apply -f k8s/50-hpa.yaml >/dev/null; }
trap restore EXIT

step "1/2  Autoscaling off, one replica each"
kubectl -n $NS delete hpa web task-service --ignore-not-found
kubectl -n $NS scale deployment/web deployment/task-service --replicas=1
kubectl -n $NS rollout status deployment/web; kubectl -n $NS rollout status deployment/task-service
sleep 15
run_locust fixed --run-time "$DURATION" "${LOAD[@]}"

step "2/2  Autoscaling on: $WARMUP of load to let it scale, then the measured run"
restore; sleep 30
run_locust warmup --run-time "$WARMUP" "${LOAD[@]}"
kubectl -n $NS get hpa
run_locust scaled --run-time "$DURATION" "${LOAD[@]}"
REPLICAS=$(kubectl -n $NS get deployment web task-service -o jsonpath='{range .items[*]}{.metadata.name}={.status.readyReplicas} {end}')

{ echo "$USERS users, $DURATION per run. Replicas after scaling: $REPLICAS"
  printf '%-22s%9s%11s%9s%10s\n' "" "req/s" "median ms" "p95 ms" "failures"
  summary "1 replica" fixed
  summary "Autoscaled" scaled
} | tee results/comparison.txt
