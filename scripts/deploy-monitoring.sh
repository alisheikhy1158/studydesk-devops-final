#!/bin/bash
# Deploys Prometheus, kube-state-metrics and Grafana.
source "$(dirname "$0")/common.sh"
MON=monitoring

kubectl apply -f monitoring/00-namespace.yaml
if ! kubectl -n $MON get secret grafana-admin >/dev/null 2>&1; then
    kubectl -n $MON create secret generic grafana-admin \
        --from-literal=password="$(openssl rand -hex 8)"
fi
kubectl -n $MON create configmap prometheus-config --from-file=monitoring/prometheus.yml \
    --dry-run=client -o yaml | kubectl apply -f -
kubectl -n $MON create configmap grafana-dashboards --from-file=monitoring/dashboards \
    --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f monitoring/10-prometheus.yaml -f monitoring/20-kube-state-metrics.yaml \
    -f monitoring/30-grafana.yaml
for name in prometheus kube-state-metrics grafana; do
    kubectl -n $MON rollout status deployment/$name --timeout=300s
done
kubectl -n $MON get pods,services
echo "Grafana user is admin. To see its password, run:"
echo "  kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.password}' | base64 -d; echo"
