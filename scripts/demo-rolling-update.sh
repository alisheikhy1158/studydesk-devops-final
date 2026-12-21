#!/bin/bash
# Moves the app to another image tag with no downtime.
# Usage: scripts/demo-rolling-update.sh <tag>      (a tag that exists on DockerHub)
source "$(dirname "$0")/common.sh"
TAG=${1:?image tag to deploy}
version() { curl -fs "$(app_url)/login" | grep -o 'id="version">[^<]*' | cut -d'>' -f2; }

step "Version before: $(version)"
start_probe; sleep 2
for pair in auth-service:studydesk-auth task-service:studydesk-tasks web:studydesk-web; do
    name=${pair%%:*}; image=${pair##*:}
    current=$(kubectl -n $NS get deployment "$name" -o jsonpath='{.spec.template.spec.containers[0].image}')
    kubectl -n $NS set image "deployment/$name" "$name=${current%/*}/$image:$TAG"
    kubectl -n $NS rollout status "deployment/$name" --timeout=300s
done
sleep 10      # the last old pod may still answer while it shuts down
step "Version after: $(version)"
kubectl -n $NS rollout history deployment/web
stop_probe
echo "To go back: kubectl -n $NS rollout undo deployment/web  (same for auth-service, task-service)"
