#!/bin/bash
# Deploys StudyDesk to Kubernetes.   Usage: scripts/deploy.sh <image-prefix> <tag>
source "$(dirname "$0")/common.sh"
PREFIX=${1:?image prefix, e.g. your DockerHub username}
TAG=${2:?image tag}

kubectl apply -f k8s/00-namespace.yaml

# Passwords are generated once, inside the cluster, and never written to Git.
if ! kubectl -n $NS get secret studydesk-secrets >/dev/null 2>&1; then
    step "Creating secrets"
    kubectl -n $NS create secret generic studydesk-secrets \
        --from-literal=db-password="$(openssl rand -hex 16)" \
        --from-literal=db-root-password="$(openssl rand -hex 16)" \
        --from-literal=secret-key="$(openssl rand -hex 32)"
fi
kubectl -n $NS create configmap mysql-init --from-file=services/init.sql \
    --dry-run=client -o yaml | kubectl apply -f -

step "Database and persistent storage"
kubectl apply -f k8s/10-mysql.yaml
kubectl -n $NS rollout status deployment/mysql --timeout=300s

step "Microservices, image tag $TAG"
for file in k8s/20-auth.yaml k8s/30-tasks.yaml k8s/40-web.yaml; do
    sed -e "s|IMAGE_PREFIX|$PREFIX|" -e "s|IMAGE_TAG|$TAG|" "$file" | kubectl apply -f -
done
kubectl apply -f k8s/50-hpa.yaml
for name in auth-service task-service web; do
    kubectl -n $NS rollout status deployment/$name --timeout=300s
done

step "Result"
kubectl -n $NS get deployments,pods,services,hpa,pvc -o wide
kubectl get pv studydesk-mysql-pv
