# ConfigMap file watch with a held file: local measurement

These files produce the held-file table in the
[English guide](../../../en/kernel/05-configmap-volume-file-reference.md) and the
[한국어 가이드](../../../ko/kernel/05-configmap-volume-file-reference.md).

## What it does

One Pod mounts one ConfigMap through two volumes. A `holder` process keeps
`/config/log_level` open on the first volume. Nothing else uses the second.
BusyBox `inotifyd` watches the file and its directory on each volume while
`held-watch.sh` changes the ConfigMap twice and then stops the holder.

| Letter | inotify event |
|---|---|
| `y` | `IN_MOVED_TO` |
| `e` | `IN_ATTRIB` |
| `D` | `IN_DELETE_SELF` |
| `x` | `IN_IGNORED` |

Changing a Pod annotation after each update triggers an early kubelet sync, so
this script says nothing about the normal update delay.

## Run

Requirements: Docker, kind, kubectl, jq and bash. Use a disposable cluster. The
script creates the namespace `held-watch` in the current context and deletes it.

```bash
cd examples/kernel/configmap-file-reference
kind create cluster --name held-watch --kubeconfig ./held-watch.kubeconfig --wait 120s \
  --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
KUBECONFIG="$PWD/held-watch.kubeconfig" ./held-watch.sh 3
kind delete cluster --name held-watch --kubeconfig ./held-watch.kubeconfig
rm ./held-watch.kubeconfig
```

## Recorded result

[`results/2026-12-22/held-watch.txt`](results/2026-12-22/held-watch.txt): three
runs on kind v0.33.0 with Kubernetes v1.37.0, Linux 6.18.35 (arm64).
