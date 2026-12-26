# systemd Autostart and File Origin Lab

> **Difficulty**: Beginner (steps 6 and 8 are intermediate)\
> **Estimated Time**: 30 minutes, plus the first image downloads\
> **Verified With**: Docker Engine 25.0.16, kind v0.33.0 (Kubernetes v1.37.0, Debian 13, systemd 257, dpkg 1.22.22), an Amazon Linux 2023 container (rpm 4.16), kubectl v1.36.2, Linux arm64\
> **Last Updated**: December 26, 2026

## Learning Objectives

- Find the configuration file and the executable behind a program that starts automatically.
- Ask which package put each file there, and see a normal file that no package owns.
- Add services, restart the node container, and confirm that only the one you `enable`d runs again.
- Compare what `dpkg` and `rpm` say when you **modify** a package file and when you **add** a new file.
- See what disappears and what comes back when a node is replaced.
- (Optional) Confirm that cron jobs and user units are not in the list of system units.

[Principles of systemd Autostart and File Origin](../../basics/07-systemd-autostart-file-origin.md) explains the reason behind each result.

## What This Lab Does Not Change

It does not change the systemd units, cron or packages of your computer. Every change happens inside lab containers, which you delete at the end. Your usual `~/.kube/config` is not touched either.

::: warning kind nodes are privileged containers
To run systemd and the kubelet inside a container, kind starts its nodes with `--privileged`. Root in a privileged container can reach the host's devices and kernel settings, so the **isolation is weak**. Use a personal computer or a disposable VM, and do not run commands that are not in this document, or programs you do not trust, inside the node.

Every `systemctl` in this document runs inside the container through a function called `node`. If you leave out `node`, the command runs on **your own computer**.
:::

## Prerequisites

- [ ] Docker running, [kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) v0.33.0, and kubectl v1.36 or later
- [ ] bash. Run the commands in order in **one newly opened terminal**. They share shell variables and functions, so do not switch terminals partway. A new terminal does not have the dedicated `KUBECONFIG`, so `kubectl` would send commands to your usual cluster.
- [ ] Internet access

We did not run this lab with Docker Desktop on macOS or Windows.

**Values in the expected output.** Times, Pod names, IP addresses and container IDs differ on every run. The `boot_id` is replaced with `11111111-2222-4333-8444-555555555555` to keep the value of the computer used for verification private. Package versions may also change later.

## Step 0: Prepare

Create a cluster with one control plane node and one worker node. Only the worker is changed.

```bash
LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/autostart-lab.XXXXXX")
export KUBECONFIG="$LAB_DIR/kubeconfig"
NODE_IMAGE=kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5
WORKER=autostart-lab-worker
cat > "$LAB_DIR/kind.yaml" <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
EOF
kind create cluster --name autostart-lab --config "$LAB_DIR/kind.yaml" --image "$NODE_IMAGE" --wait 120s
kubectl wait --for=condition=Ready node --all --timeout=120s

# Run a command inside the worker node, never on your own computer.
node() { docker exec "$WORKER" "$@"; }

# Wait up to 60 seconds for a service in the worker node to become active.
wait_active() {
  for _ in $(seq 60); do
    node systemctl is-active --quiet "$1" 2>/dev/null && return 0
    sleep 1
  done
  echo "$1 is not active. Check: docker logs $WORKER" >&2
  return 1
}
```

Continue when the last two lines look like this.

```text
node/autostart-lab-control-plane condition met
node/autostart-lab-worker condition met
```

## Step 1: Follow an Autostart Entry to Its Files

Look at the first program that ran on the node and at what is scheduled to run later.

```bash
node ps -p 1 -o pid,args
node realpath /sbin/init
node systemctl list-timers --all --no-pager
```

```text
    PID COMMAND
      1 /sbin/init
/usr/lib/systemd/systemd
NEXT                         LEFT LAST PASSED UNIT                         ACTIVATES
Sat 2026-12-26 09:32:25 UTC 14min -         - systemd-tmpfiles-clean.timer systemd-tmpfiles-clean.service

1 timers listed.
```

PID 1 is `/sbin/init`, and resolving the link shows that the real file is systemd. When its time comes, the timer `systemd-tmpfiles-clean.timer` starts the service of the same name (`ACTIVATES`).

Now ask which files make up a unit.

```bash
# Show which files a unit is made of: the unit file, its drop-ins, and the programs it starts.
parts() {
  node systemctl show "$1" -p FragmentPath -p DropInPaths --no-pager
  node systemctl show "$1" -p ExecStartPre -p ExecStart -p ExecStartPost --no-pager |
    sed -n 's/^\(Exec[A-Za-z]*\)=.*argv\[\]=\(.*\) ; ignore_errors=.*/\1: \2/p'
}
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
parts kubelet.service
```

```text
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=
ExecStart: systemd-tmpfiles --clean
---
FragmentPath=/etc/systemd/system/kubelet.service
DropInPaths=/etc/systemd/system/kubelet.service.d/10-kubeadm.conf /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre: /bin/sh -euc if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi
ExecStartPre: /bin/sh -euc if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi
ExecStart: /usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
```

- `FragmentPath` is the unit file systemd actually read. The cleanup units are in `/usr/lib`, and the kubelet unit is in `/etc`.
- `DropInPaths` lists the configuration fragments added to it. The kubelet has two.
- The `Exec…` lines are the commands it runs. Before its main program, the kubelet unit also runs another script through `/bin/sh`.

For a program written without a path, such as `systemd-tmpfiles`, get the full path. Then see which file each `Exec…` line of the kubelet is written in.

```bash
node sh -c 'command -v systemd-tmpfiles'
node systemctl cat kubelet.service --no-pager | grep -E '^# /|^Exec'
```

```text
/usr/bin/systemd-tmpfiles
# /etc/systemd/system/kubelet.service
ExecStart=/usr/bin/kubelet
# /etc/systemd/system/kubelet.service.d/10-kubeadm.conf
ExecStart=
ExecStart=/usr/bin/kubelet $KUBELET_KUBECONFIG_ARGS $KUBELET_CONFIG_ARGS $KUBELET_KUBEADM_ARGS $KUBELET_EXTRA_ARGS
# /etc/systemd/system/kubelet.service.d/11-kind.conf
ExecStartPre=/bin/sh -euc "if [ -f /sys/fs/cgroup/cgroup.controllers ]; then /kind/bin/create-kubelet-cgroup-v2.sh; fi"
ExecStartPre=/bin/sh -euc "if [ ! -f /sys/fs/cgroup/cgroup.controllers ] && [ ! -d /sys/fs/cgroup/systemd/kubelet ]; then mkdir -p /sys/fs/cgroup/systemd/kubelet; fi"
```

The lines that start with `#` are file paths. `10-kubeadm.conf` cleared the unit file's command with an empty `ExecStart=` and wrote a new one, and `11-kind.conf` added the scripts that run first. Reading only the unit file would have told you neither.

## Step 2: Which Package Put It There?

kind nodes are based on Debian, so you ask `dpkg` rather than `rpm`. `-S` finds the package that owns a path.

```bash
node dpkg -S /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
node dpkg -S /etc/systemd/system/kubelet.service
node dpkg -S /usr/bin/kubelet
```

```text
systemd: /usr/lib/systemd/system/systemd-tmpfiles-clean.service
systemd: /usr/bin/systemd-tmpfiles
dpkg-query: no path found matching pattern /etc/systemd/system/kubelet.service
dpkg-query: no path found matching pattern /usr/bin/kubelet
```

For the cleanup service, both the configuration file and the executable belong to the `systemd` package. **For the kubelet, neither is in the package records.** It is still the core program of this node, and it is normal: kind copied the files in when it built the image instead of installing a package. "Not in a package" does not mean malicious. It means **you have to ask somewhere else who put it there**.

### Resolve the path before you ask

`dpkg -S` has one trap.

```bash
node dpkg -S /bin/bash
node realpath /bin/bash
node dpkg -S /usr/bin/bash
```

```text
dpkg-query: no path found matching pattern /bin/bash
/usr/bin/bash
bash: /usr/bin/bash
```

It is the same file, but asking for `/bin/bash` finds nothing. On this distribution `/bin` is a link to `/usr/bin`, and dpkg only looks for the path as it was recorded. **Get the real path with `realpath` first**, then ask.

## Step 3: Add Services and Restart

Add a script that only records the time, and two services that call it. You `enable` `lab-clock` and only `start` `lab-manual`.

```bash
docker exec -i "$WORKER" sh -c 'cat > /usr/local/bin/lab-clock && chmod 755 /usr/local/bin/lab-clock' <<'EOF'
#!/bin/sh
# Harmless: append the time to a log file, then sleep.
echo "$(date -u +%FT%TZ) started by $1" >> /var/log/lab-clock.log
exec sleep infinity
EOF
for name in lab-clock lab-manual; do
  docker exec -i "$WORKER" sh -c "cat > /etc/systemd/system/$name.service" <<EOF
[Unit]
Description=Lab: record the start time ($name)

[Service]
ExecStart=/usr/local/bin/lab-clock $name

[Install]
WantedBy=multi-user.target
EOF
done
node systemctl daemon-reload
node systemctl enable --now lab-clock.service
node systemctl start lab-manual.service
node systemctl is-enabled lab-clock.service lab-manual.service
node ls -l /etc/systemd/system/multi-user.target.wants/
node cat /var/log/lab-clock.log
```

```text
Created symlink '/etc/systemd/system/multi-user.target.wants/lab-clock.service' → '/etc/systemd/system/lab-clock.service'.
enabled
disabled
total 0
lrwxrwxrwx. 1 root root 38 Aug 20 11:30 containerd.service -> /etc/systemd/system/containerd.service
lrwxrwxrwx. 1 root root 35 Aug 20 11:30 kubelet.service -> /etc/systemd/system/kubelet.service
lrwxrwxrwx. 1 root root 37 Dec 26 09:18 lab-clock.service -> /etc/systemd/system/lab-clock.service
lrwxrwxrwx. 1 root root 44 Aug 20 11:30 undo-mount-hacks.service -> /etc/systemd/system/undo-mount-hacks.service
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
```

Both are running now, but only `lab-clock` got a link in the `multi-user.target.wants` directory. Creating that link is what `enable` did.

Now restart the node container.

```bash
boot_info() {
  echo "PID 1 started: $(node ps -p 1 -o lstart=)"
  echo "boot_id:       $(node cat /proc/sys/kernel/random/boot_id)"
}
boot_info
docker restart "$WORKER"
wait_active lab-clock.service
boot_info
node systemctl is-active lab-clock.service lab-manual.service
node cat /var/log/lab-clock.log
```

```text
PID 1 started: Sat Dec 26 09:17:24 2026
boot_id:       11111111-2222-4333-8444-555555555555
autostart-lab-worker
PID 1 started: Sat Dec 26 09:18:02 2026
boot_id:       11111111-2222-4333-8444-555555555555
active
inactive
2026-12-26T09:18:01Z started by lab-clock
2026-12-26T09:18:01Z started by lab-manual
2026-12-26T09:18:03Z started by lab-clock
```

Only `lab-clock` ran again. The third line of the log is the evidence. The files of `lab-manual` are still there, but no link calls it, so it is `inactive`.

### Trace back from a running program

So far you already knew the service name. In practice you first see an **unfamiliar program**. Suppose the process list shows `sleep infinity`. What started it? Give `systemctl status` a PID and it tells you which unit the process belongs to.

```bash
node ps -eo pid,ppid,lstart,args | grep -E 'PID|[s]leep infinity'
PID=$(node ps -eo pid,args | awk '/[s]leep infinity/ {print $1; exit}')
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-dependencies --reverse --no-pager lab-clock.service
echo ---
node systemctl cat lab-clock.service --no-pager
```

Values such as the PID and memory differ on every run.

```text
    PID    PPID                  STARTED COMMAND
    131       1 Sat Dec 26 09:18:02 2026 sleep infinity
● lab-clock.service - Lab: record the start time (lab-clock)
     Loaded: loaded (/etc/systemd/system/lab-clock.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:18:03 UTC; 1s ago
 Invocation: c72a4e1131e94e2f85fb7200f21825f3
   Main PID: 131 (sleep)
      Tasks: 1 (limit: 22769)
     Memory: 176K (peak: 1.7M)
        CPU: 6ms
     CGroup: /system.slice/lab-clock.service
             └─131 sleep infinity
---
lab-clock.service
● └─multi-user.target
●   └─graphical.target
---
# /etc/systemd/system/lab-clock.service
[Unit]
Description=Lab: record the start time (lab-clock)

[Service]
ExecStart=/usr/local/bin/lab-clock lab-clock

[Install]
WantedBy=multi-user.target
```

1. The process is called `sleep`, but the unit is `lab-clock.service`. The script replaced itself with `exec sleep` at the end, so the name alone does not tell you.
2. What calls this unit is `multi-user.target`, which in turn is called by `graphical.target`. On this node `default.target` is `graphical.target`, so both are activated at boot.
3. Reading the unit file shows that the real executable is `/usr/local/bin/lab-clock`.

You have found both the configuration file and the executable. In step 4 you ask where these two files came from.

### Restarting a container is not rebooting a server

In the output right after the restart, the start time of PID 1 changed but **`boot_id` did not**. Restarting the container runs systemd from the beginning, but the kernel does not start again.

| | Restarting the node container | Rebooting a server |
|---|---|---|
| systemd (PID 1) reads the units and starts them again | Yes | Yes |
| Firmware, boot loader, kernel, initramfs | Skipped | Run |
| `boot_id` | Same | New |

This lab shows only the first row. On a server you can use `boot_id` to judge whether something ran again after a reboot. Here you cannot.

## Step 4: Does the Package Check Show Added Files?

Define a function that asks two questions about each file: **which package put it here**, and **is the content still the same**?

```bash
# Ask two questions about each file: which package put it here, and is the content still the same?
origin() {
  docker exec -i "$WORKER" bash -s -- "$@" <<'EOF'
for path in "$@"; do
  real=$(realpath "$path")
  if owner=$(dpkg -S "$real" 2>/dev/null); then
    package=${owner%%: *}
    if dpkg -V "$package" | grep -q "^..5.* $real\$"; then state=CHANGED; else state="no change found"; fi
    echo "$path -> package $package, $state"
  else
    echo "$path -> no package"
  fi
done
EOF
}
origin /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
origin /etc/systemd/system/kubelet.service /usr/bin/kubelet
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles
```

```text
/etc/systemd/system/lab-clock.service -> no package
/usr/local/bin/lab-clock -> no package
/etc/systemd/system/kubelet.service -> no package
/usr/bin/kubelet -> no package
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, no change found
/usr/bin/systemd-tmpfiles -> package systemd, no change found
```

The answers for `lab-clock` and `kubelet` are **identical**. You added one a moment ago, and the other is a normal program that came with the image. The package records cannot tell them apart.

`dpkg -V` compares the files of every installed package with the records. Will the service you added appear?

```bash
# "missing" lines are files this slim image left out on purpose, such as manuals.
node dpkg -V > "$LAB_DIR/verify.txt"
echo "exit code: $?"
grep -c '^missing' "$LAB_DIR/verify.txt"
grep -v '^missing' "$LAB_DIR/verify.txt"
grep -c lab-clock "$LAB_DIR/verify.txt"
```

```text
exit code: 0
5446
??5?????? c /etc/systemd/journald.conf
0
```

- The last `0` is the number of lines that mention `lab-clock`. **Newly added files do not appear in the check at all.**
- The 5,446 `missing` lines are manuals, translations and similar files that this image leaves out to save space. They are normal for this image, so later steps filter them out. On an ordinary server, `missing` means a file that should be there is gone, so look into it instead of filtering it.
- The `5` on `journald.conf` means the fingerprint of its content differs from the record, and `c` marks a file that the package registered as a configuration file. kind edited it when building the image, so this is normal too.
- There are differences, yet the **exit code is 0**. Do not rely on the exit code of `dpkg -V` in scripts.

## Step 5: What If You Modify a Package File?

Now do the opposite and touch files that a package installed. Add a comment to the service's unit file, append an empty line to the executable, and change only the permissions of the timer file. None of this affects how they work.

```bash
node sh -c 'echo "# edited in the lab" >> /usr/lib/systemd/system/systemd-tmpfiles-clean.service'
node sh -c 'echo >> /usr/bin/systemd-tmpfiles'
node chmod 600 /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
node dpkg -V systemd | grep -v '^missing'
origin /usr/lib/systemd/system/systemd-tmpfiles-clean.service /usr/bin/systemd-tmpfiles \
  /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
```

```text
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
/usr/lib/systemd/system/systemd-tmpfiles-clean.service -> package systemd, CHANGED
/usr/bin/systemd-tmpfiles -> package systemd, CHANGED
/usr/lib/systemd/system/systemd-tmpfiles-clean.timer -> package systemd, no change found
```

The two files with changed content appear. **The timer, whose permissions changed, does not.** A `?` means the check was not performed. dpkg currently compares only the fingerprint (md5) of the content.

### Changing behavior without modifying: extend and override

You can change behavior without touching package files. Put a drop-in in `/etc`, and copy the timer unit to `/etc`.

```bash
node mkdir /etc/systemd/system/systemd-tmpfiles-clean.service.d
docker exec -i "$WORKER" sh -c 'cat > /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf' <<'EOF'
[Service]
ExecStartPost=/bin/sh -c 'echo "$(date -u +%%FT%%TZ) started by drop-in" >> /var/log/lab-clock.log'
EOF
node cp /usr/lib/systemd/system/systemd-tmpfiles-clean.timer /etc/systemd/system/
node systemctl daemon-reload
parts systemd-tmpfiles-clean.timer
echo ---
parts systemd-tmpfiles-clean.service
echo ---
node systemctl start systemd-tmpfiles-clean.service
node tail -n 1 /var/log/lab-clock.log
node dpkg -V systemd | grep -v '^missing'
```

```text
FragmentPath=/etc/systemd/system/systemd-tmpfiles-clean.timer
DropInPaths=
---
FragmentPath=/usr/lib/systemd/system/systemd-tmpfiles-clean.service
DropInPaths=/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
ExecStart: systemd-tmpfiles --clean
ExecStartPost: /bin/sh -c echo "$(date -u +%FT%TZ) started by drop-in" >> /var/log/lab-clock.log
---
2026-12-26T09:18:08Z started by drop-in
??5?????? c /etc/systemd/journald.conf
??5??????   /usr/bin/systemd-tmpfiles
??5??????   /usr/lib/systemd/system/systemd-tmpfiles-clean.service
```

- The timer's `FragmentPath` moved to `/etc`. The original in `/usr/lib` is no longer read.
- The service still uses the unit file in `/usr/lib`, but the `ExecStartPost` added by the drop-in really ran.
- The output of `dpkg -V` is **the same as before**, because both files are new additions.

Ask systemd, and these changes become visible.

```bash
node systemd-delta --no-pager --diff=false systemd/system | grep tmpfiles-clean
origin /etc/systemd/system/systemd-tmpfiles-clean.timer \
  /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf /bin/sh
```

```text
[OVERRIDDEN] /etc/systemd/system/systemd-tmpfiles-clean.timer → /usr/lib/systemd/system/systemd-tmpfiles-clean.timer
[EXTENDED]   /usr/lib/systemd/system/systemd-tmpfiles-clean.service → /etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf
/etc/systemd/system/systemd-tmpfiles-clean.timer -> no package
/etc/systemd/system/systemd-tmpfiles-clean.service.d/lab.conf -> no package
/bin/sh -> package dash, no change found
```

`[OVERRIDDEN]` marks a hidden file and `[EXTENDED]` an added fragment. Look at the last line too. The first program the drop-in calls, `/bin/sh`, is a normal file from the `dash` package. **If you had asked only about the executable, the answer would have been "nothing wrong".** You also have to look at the configuration file and at what is passed to the shell.

## Step 6: What If the Node Is Replaced?

Start a DaemonSet and check whether there is a systemd inside it.

```bash
kubectl apply -f - <<'EOF'
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: lab-agent
spec:
  selector:
    matchLabels: {app: lab-agent}
  template:
    metadata:
      labels: {app: lab-agent}
    spec:
      terminationGracePeriodSeconds: 1
      containers:
        - name: agent
          image: public.ecr.aws/docker/library/debian:trixie-slim
          command: ["sleep", "infinity"]
EOF
kubectl rollout status daemonset/lab-agent --timeout=120s
kubectl exec daemonset/lab-agent -- sh -c 'echo "PID 1: $(cat /proc/1/comm)"; command -v systemctl || echo "no systemctl"'
kubectl get pods -l app=lab-agent -o wide
```

This is the end of the expected output.

```text
daemon set "lab-agent" successfully rolled out
PID 1: sleep
no systemctl
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                   NOMINATED NODE   READINESS GATES
lab-agent-zw6bw   1/1     Running   0          4s    10.244.1.2   autostart-lab-worker   <none>           <none>
```

PID 1 of this container is `sleep`, not systemd. The method you used on the node cannot tell you who started this Pod. The configuration that started it is not a file on the node but the DaemonSet in the cluster.

Now throw the worker node away, create a new node from the same image, and join it to the cluster. In a real cluster a node group or an autoscaler does this. The `docker run` options follow the ones kind uses to create a node. This is not an official kind feature, so it may not work with other versions.

```bash
kubectl delete node "$WORKER"
docker rm -f -v "$WORKER"

WORKER=autostart-lab-worker2
docker run -d --name "$WORKER" --hostname "$WORKER" \
  --label io.x-k8s.kind.cluster=autostart-lab --label io.x-k8s.kind.role=worker \
  --privileged --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  --cgroupns=private --network kind --tmpfs /tmp --tmpfs /run --volume /var \
  --volume /lib/modules:/lib/modules:ro "$NODE_IMAGE"
wait_active containerd.service

JOIN=$(docker exec autostart-lab-control-plane kubeadm token create --print-join-command)
node $JOIN --ignore-preflight-errors=all > "$LAB_DIR/join.log" 2>&1
kubectl wait --for=create "node/$WORKER" --timeout=60s
kubectl wait --for=condition=Ready "node/$WORKER" --timeout=120s
kubectl rollout status daemonset/lab-agent --timeout=120s
```

These are the lines to check in the expected output.

```text
node/autostart-lab-worker2 condition met
node/autostart-lab-worker2 condition met
daemon set "lab-agent" successfully rolled out
```

See what the new node has.

```bash
kubectl get pods -l app=lab-agent -o wide --field-selector "spec.nodeName=$WORKER"
node ls /etc/systemd/system/lab-clock.service /usr/local/bin/lab-clock
node systemctl is-active kubelet.service
```

```text
NAME              READY   STATUS    RESTARTS   AGE   IP           NODE                    NOMINATED NODE   READINESS GATES
lab-agent-z9d5r   1/1     Running   0          4s    10.244.2.2   autostart-lab-worker2   <none>           <none>
ls: cannot access '/etc/systemd/system/lab-clock.service': No such file or directory
ls: cannot access '/usr/local/bin/lab-clock': No such file or directory
active
```

| | On the new node | Why |
|---|---|---|
| `lab-clock` | Gone | It existed only on the old node's disk |
| `kubelet` | Present | It is part of the node image |
| `lab-agent` Pod | Running again | The DaemonSet stored in the cluster has it created on the new node too |

**What comes back after a node replacement is what has its configuration outside the node.**

## Step 7: Ask rpm the Same Questions

On servers that use rpm, such as Amazon Linux 2023, the commands and the answers differ a little. Checking packages does not need systemd, so this time you use an ordinary container **without privileges**. Install the `cronie` package, which contains cron, and ask.

```bash
docker run -d --name autostart-lab-rpm public.ecr.aws/amazonlinux/amazonlinux:2023 sleep infinity
rpm_box() { docker exec autostart-lab-rpm "$@"; }
rpm_box dnf -q -y install cronie > "$LAB_DIR/dnf.log" 2>&1
UNIT=/usr/lib/systemd/system/crond.service
rpm_box rpm -qf "$UNIT" /usr/sbin/crond /bin/bash
rpm_box rpm -V cronie
echo "exit code: $?"
```

This is the expected output after the container ID.

```text
cronie-1.5.7-1.amzn2023.0.2.aarch64
cronie-1.5.7-1.amzn2023.0.2.aarch64
bash-5.2.15-1.amzn2023.0.2.aarch64
exit code: 0
```

rpm answered for all three paths, including `/bin/bash`. When nothing is wrong, `rpm -V` prints nothing.

Change the content of the unit file, change only the permissions of the executable, and add a new unit.

```bash
rpm_box sh -c "echo '# edited in the lab' >> $UNIT"
rpm_box chmod 600 /usr/sbin/crond
rpm_box sh -c 'echo "# added in the lab" > /usr/lib/systemd/system/lab-clock.service'
rpm_box rpm -V cronie
echo "exit code: $?"
rpm_box rpm -qf /usr/lib/systemd/system/lab-clock.service
```

```text
S.5....T.    /lib/systemd/system/crond.service
.M.......    /usr/sbin/crond
exit code: 1
file /usr/lib/systemd/system/lab-clock.service is not owned by any package
```

You edited `/usr/lib/systemd/system/crond.service`, but the output says `/lib/systemd/system/crond.service`. `rpm -V` prints **the path recorded in the package**, and here `/lib` is a link to `/usr/lib`. When you search the output for a path, resolve the links on both sides before comparing.

| | dpkg (steps 4 and 5) | rpm (step 7) |
|---|---|---|
| A newly added file | Not in the check | Not in the check |
| A file with changed content | Marked `5` | Marked `S` (size), `5` (fingerprint), `T` (time) |
| A file with only its permissions changed | Not shown | Marked `M` |
| Exit code when there are differences | 0 | 1 |
| Asking for the owning package | `dpkg -S`, with the path resolved | `rpm -qf` |

The first row is the same for both tools. **`-V` cannot find a file that is not in the records. You have to ask about the owner of each file.**

## Step 8: cron and user units (optional)

Every entry so far was a system unit. Now create two that you miss if you look only at the unit list. A kind node has no cron, and its login manager (`systemd-logind`) is not running, so install and start them on the new node from step 6.

First, cron. Add a job that runs `sleep 45` every minute, then ask for the unit of that process.

```bash
node sh -c 'apt-get -qq update && DEBIAN_FRONTEND=noninteractive apt-get -qq install -y --no-install-recommends cron libpam-systemd' > "$LAB_DIR/apt.log" 2>&1
node systemctl start cron.service systemd-logind.service
echo '* * * * * root exec sleep 45' | docker exec -i "$WORKER" sh -c 'cat > /etc/cron.d/lab-cron'
# cron runs this job at the start of every minute, so wait up to 90 seconds.
for _ in $(seq 90); do PID=$(node pgrep -xf 'sleep 45') && break; sleep 1; done
node systemctl status "$PID" --no-pager --lines=0
echo ---
node dpkg -S /usr/sbin/cron
node dpkg -S /etc/cron.d/lab-cron
```

```text
● cron.service - Regular background program processing daemon
     Loaded: loaded (/usr/lib/systemd/system/cron.service; enabled; preset: enabled)
     Active: active (running) since Sat 2026-12-26 09:19:00 UTC; 1min 1s ago
 Invocation: 4128ded07a974543acf079aa30af30cd
       Docs: man:cron(8)
   Main PID: 1064 (cron)
      Tasks: 3 (limit: 22769)
     Memory: 1M (peak: 1.7M)
        CPU: 12ms
     CGroup: /system.slice/cron.service
             ├─1064 /usr/sbin/cron -f
             ├─1424 /usr/sbin/CRON -f
             └─1426 sleep 45
---
cron: /usr/sbin/cron
dpkg-query: no path found matching pattern /etc/cron.d/lab-cron
```

The unit is `cron.service`, a normal program from the `cron` package. But `sleep 45` is written in **`/etc/cron.d/lab-cron`, which is not in a package**. If you stop at the unit, you do not find it.

Next, a unit that belongs to an ordinary user. Create `labuser` and put a unit and its enabling link in the home directory. This does by hand what `systemctl --user enable` does. Then turn linger on.

```bash
node useradd -m labuser
node mkdir -p /home/labuser/.config/systemd/user/default.target.wants
docker exec -i "$WORKER" sh -c 'cat > /home/labuser/.config/systemd/user/lab-user.service' <<'EOF'
[Unit]
Description=Lab: a user service

[Service]
ExecStart=/usr/bin/sleep infinity

[Install]
WantedBy=default.target
EOF
node ln -s ../lab-user.service /home/labuser/.config/systemd/user/default.target.wants/
echo "linger off: $(node pgrep -u labuser -xf '/usr/bin/sleep infinity' || echo 'not running')"
node loginctl enable-linger labuser
for _ in $(seq 30); do PID=$(node pgrep -u labuser -xf '/usr/bin/sleep infinity') && break; sleep 1; done
echo "linger on:  running, PID $PID"
node loginctl list-users --no-pager
echo ---
node systemctl status "$PID" --no-pager --lines=0
echo ---
node systemctl list-unit-files --no-pager 'lab-*'
node ls /var/lib/systemd/linger
node find /home -path '*/systemd/user/*' -name '*.service'
```

```text
linger off: not running
linger on:  running, PID 1506
 UID USER    LINGER STATE
1000 labuser yes    lingering

1 users listed.
---
● user@1000.service - User Manager for UID 1000
     Loaded: loaded (/usr/lib/systemd/system/user@.service; static)
    Drop-In: /usr/lib/systemd/system/user@.service.d
             └─10-login-barrier.conf
     Active: active (running) since Sat 2026-12-26 09:20:02 UTC; 1s ago
 Invocation: dd3e90297176417696158c6bb4ebbedc
       Docs: man:user@.service(5)
   Main PID: 1493 (systemd)
     Status: "Ready."
      Tasks: 3
     Memory: 4.5M (peak: 8.5M)
        CPU: 43ms
     CGroup: /user.slice/user-1000.slice/user@1000.service
             ├─app.slice
             │ └─lab-user.service
             │   └─1506 /usr/bin/sleep infinity
             └─init.scope
               ├─1493 /usr/lib/systemd/systemd --user
               └─1495 "(sd-pam)"
---
UNIT FILE STATE PRESET

0 unit files listed.
labuser
/home/labuser/.config/systemd/user/default.target.wants/lab-user.service
/home/labuser/.config/systemd/user/lab-user.service
```

- The service started **without a login** when linger was turned on. `lingering` under `STATE` means the user has no login session and is there only because of linger. Turning linger on starts that user's systemd right away, and from the next boot it starts at boot.
- `systemctl status` goes only as far as `user@1000.service`. `lab-user.service` appears below it, under `CGroup`.
- You asked as root and still got **0** `lab-*` units. Other users' units are not in the list of system units. You find them by looking at the files in the linger directory and the home directories, as the last two commands do.

## Cleanup

Delete only the cluster, container and files this lab created. The node you added carries kind's labels, so it is deleted with the cluster.

```bash
kind delete cluster --name autostart-lab
docker rm -f -v autostart-lab-rpm
rm -f -- "${LAB_DIR:?}"/{kubeconfig,kind.yaml,verify.txt,join.log,dnf.log,apt.log}
rmdir -- "${LAB_DIR:?}"
unset KUBECONFIG LAB_DIR NODE_IMAGE WORKER PID JOIN UNIT
unset -f node wait_active parts boot_info origin rpm_box
docker ps -a --filter name=autostart-lab --format '{{.Names}}'
```

```text
Deleting cluster "autostart-lab" ...
Deleted nodes: ["autostart-lab-worker2" "autostart-lab-control-plane"]
autostart-lab-rpm
```

The final `docker ps` prints the names of lab containers that are **left**, so nothing is added when cleanup succeeds. You can close this terminal. The kind node, Debian and Amazon Linux images and the `kind` Docker network were not removed because other work may be using them. If you do not need the images, check with `docker image ls` and delete them yourself.

## Summarize Your Results

Fill in the blanks with your results.

| File | Which package | Shown by `dpkg -V`? | Runs after the restart? |
|---|---|---|---|
| `kubelet.service` and `/usr/bin/kubelet` | | | |
| `lab-clock.service` and its script | | | |
| `lab-manual.service` | | | |
| `systemd-tmpfiles-clean.service` with the added comment | | | (called by the timer) |
| The drop-in `lab.conf` | | | (when the service runs) |

<details>
<summary>Show Example Answer</summary>

| File | Which package | Shown by `dpkg -V`? | Runs after the restart? |
|---|---|---|---|
| `kubelet.service` and `/usr/bin/kubelet` | None (from the kind image) | No | Yes |
| `lab-clock.service` and its script | None (you added them) | No | Yes |
| `lab-manual.service` | None (you added it) | No | No |
| `systemd-tmpfiles-clean.service` with the added comment | `systemd` | Yes | (called by the timer) |
| The drop-in `lab.conf` | None (you added it) | No | (when the service runs) |

</details>

## Verification Scope

On December 26, 2026, we extracted the 22 `bash` blocks of this document, ran them unchanged from start to finish in the environment above, and copied the output. The only replaced value is `boot_id`. We did not run the lab on x86_64, macOS or Windows.

Step 8 shows only the moment linger is turned on. The [measurements in the blog post](https://blog.atomai.click/unpackaged-autostart-services/#survive) (in Korean) cover real reboots, logins and logouts on servers.

## Next Steps

- [Principles of systemd Autostart and File Origin Quiz](../../quizzes/basics/07-systemd-autostart-file-origin-quiz.md)
- For a script that checks your own servers and for what to do before deleting an unknown entry, see [how to check](https://blog.atomai.click/unpackaged-autostart-services/#check) and [the response order](https://blog.atomai.click/unpackaged-autostart-services/#found) in the blog post (in Korean).
