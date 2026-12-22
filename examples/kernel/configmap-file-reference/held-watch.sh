#!/usr/bin/env bash
# What does an inotify file watch receive when another process holds the old file open?
# usage: KUBECONFIG=<kind kubeconfig> ./held-watch.sh [runs]
# Creates and deletes the namespace held-watch in the current context. Use a disposable cluster.
set -euo pipefail
cd "$(dirname "$0")"
k() { kubectl --namespace held-watch "$@"; }
events() { k logs held-watch -c "$1" | awk '{printf "%s%s:%s", (NR > 1 ? " " : ""), $1, ($3 ? $3 : "log_level")}'; }
show() {
  printf '%-22s path=%-5s held-fd=%s\n' "$1" "$(k exec held-watch -c holder -- cat /config/log_level)" \
    "$(k exec held-watch -c holder -- sh -c 'ls -l /proc/1/fd | grep "/config/.*(deleted)" >/dev/null && echo deleted || echo current')"
  printf '  watch-own    %s\n  watch-shared %s\n' "$(events watch-own)" "$(events watch-shared)"
}
change() {
  k patch configmap held-watch -p "{\"data\":{\"log_level\":\"$1\"}}" > /dev/null
  k annotate pod held-watch "changed-to=$1" --overwrite > /dev/null   # triggers an early kubelet sync
  for _ in $(seq 1 120); do
    [ "$(k exec held-watch -c holder -- cat /config/log_level)" = "$1" ] && break
    sleep 1
  done
  sleep 2   # let the old directory be deleted and the events be logged
}

kubectl version -o json | jq -r '"server \(.serverVersion.gitVersion)"'
kubectl create namespace held-watch > /dev/null
trap 'kubectl delete namespace held-watch --wait=true > /dev/null' EXIT
kubectl --namespace held-watch wait --for=create serviceaccount/default --timeout=60s > /dev/null
for run in $(seq 1 "${1:-3}"); do
  echo "== run $run"
  k create configmap held-watch --from-literal=log_level=INFO > /dev/null
  k apply -f held-watch.yaml > /dev/null
  k wait --for=condition=Ready pod/held-watch --timeout=120s > /dev/null
  sleep 1
  change DEBUG; show "after change 1"
  change WARN;  show "after change 2"
  k exec held-watch -c holder -- kill -TERM 1
  k wait pod/held-watch --timeout=60s --for=jsonpath='{.status.containerStatuses[?(@.name=="holder")].restartCount}'=1 > /dev/null
  k wait --for=condition=Ready pod/held-watch --timeout=60s > /dev/null
  sleep 2; show "after holder restarted"
  k delete pod/held-watch configmap/held-watch --wait=true > /dev/null
done
