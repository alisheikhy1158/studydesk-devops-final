#!/bin/bash
# Kills a web pod while checking that the application keeps answering.
source "$(dirname "$0")/common.sh"
step "Before"; kubectl -n $NS get pods -l app=web -o wide
VICTIM=$(kubectl -n $NS get pods -l app=web -o jsonpath='{.items[0].metadata.name}')
start_probe; sleep 2

step "Terminating $VICTIM"
kubectl -n $NS delete pod "$VICTIM" --wait=false
START=$(date +%s)
kubectl -n $NS wait --for=delete "pod/$VICTIM" --timeout=90s
kubectl -n $NS rollout status deployment/web --timeout=120s
echo "Back to full strength after $(( $(date +%s) - START )) seconds"

step "After (note the new pod name and age)"
kubectl -n $NS get pods -l app=web -o wide
kubectl -n $NS get events --sort-by=.lastTimestamp | grep -E 'pod/web|replicaset/web' | tail -6 || true
stop_probe
