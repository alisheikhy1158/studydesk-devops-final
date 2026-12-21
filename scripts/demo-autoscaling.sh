#!/bin/bash
# Raises the load step by step and records how the number of replicas follows it.
source "$(dirname "$0")/common.sh"; source scripts/load.sh
export STAGES=${STAGES:-"10:60,40:90,100:150"}
step "Before"; kubectl -n $NS get hpa
start_recorder results/autoscaling.csv
run_locust autoscaling
step "Load stopped. Watching the scale-down for ${COOLDOWN:-180} seconds"
sleep "${COOLDOWN:-180}"
stop_recorder
kubectl -n $NS describe hpa web | sed -n '/^Events/,$p'
echo "Saved: results/autoscaling.csv and results/autoscaling.html"
