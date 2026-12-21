#!/bin/bash
# Removes everything StudyDesk created. Touches nothing else on the machine:
# with Minikube's Docker driver the cluster itself is a container, so a blanket
# "remove all containers" would delete the cluster.
source "$(dirname "$0")/common.sh"

step "Kubernetes: application, autoscalers, storage and monitoring"
kubectl delete namespace studydesk monitoring --ignore-not-found --timeout=180s
kubectl delete pv studydesk-mysql-pv --ignore-not-found --timeout=60s
kubectl delete clusterrole,clusterrolebinding studydesk-prometheus studydesk-kube-state-metrics --ignore-not-found
if command -v minikube >/dev/null; then minikube ssh -- sudo rm -rf /data/studydesk-mysql; fi

step "Docker: containers and images of this application"
docker compose --profile test down --volumes --remove-orphans
docker ps -aq --filter name=studydesk-locust | xargs -r docker rm -f
docker images --format '{{.Repository}}:{{.Tag}}' | { grep -E '(^|/)studydesk-(web|auth|tasks|selenium):' || true; } \
    | xargs -r docker rmi -f

step "What is left"
kubectl get namespaces
kubectl get pv
docker ps
