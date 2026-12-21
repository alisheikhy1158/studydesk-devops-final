#!/bin/bash
# Replaces the MySQL pod and proves that stored data is still there.
source "$(dirname "$0")/common.sh"
URL=$(app_url); JAR=$(mktemp); USER="persist-$(date +%s)"; TASK="Saved before the restart"
trap 'rm -f "$JAR"' EXIT
curl -fs -o /dev/null -d "username=$USER&password=persist-pass" "$URL/register"
curl -fs -o /dev/null -c "$JAR" -d "username=$USER&password=persist-pass" "$URL/login"
curl -fs -o /dev/null -b "$JAR" --data-urlencode "title=$TASK" "$URL/tasks"
step "Task stored. Deleting the MySQL pod"
kubectl -n $NS get pods -l app=mysql
kubectl -n $NS delete pod -l app=mysql
kubectl -n $NS rollout status deployment/mysql --timeout=180s
kubectl -n $NS get pods -l app=mysql
for _ in $(seq 1 30); do curl -fs -o /dev/null "$URL/ready" && break; sleep 2; done
curl -fs -b "$JAR" "$URL/" | grep -q "$TASK"
echo "The task is still there: data survived on the PersistentVolume."
