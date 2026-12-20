#!/usr/bin/env bash
# Shows on one Linux host that containers share the host kernel.
#
# Local only: it starts two Docker containers, reads /proc and /sys, runs
# syscall_probe.py and removes the containers again. It creates no cloud
# resource and runs no exploit. One step reads the kernel log with sudo.
#
# Usage: ./measure.sh [output-directory]
set -u

here=$(cd "$(dirname "$0")" && pwd)
out=${1:-$here/results/$(date -u +%F)}
mkdir -p "$out"
cd "$here" || exit 1

# Print a command the way a reader would type it, then run it.
run() {
  printf '$ %s\n' "$1"
  bash -c "$1" 2>&1
  echo
}

cleanup() {
  docker rm -f ep01-alpine ep01-debian >/dev/null 2>&1
}
trap cleanup EXIT
cleanup

scene_00_setup() {
  run "docker version --format 'Docker Engine {{.Server.Version}} on {{.Server.Os}}/{{.Server.Arch}}'"
  run "docker info --format 'runtime={{.DefaultRuntime}} cgroup=v{{.CgroupVersion}} security={{.SecurityOptions}}'"
  run "docker run -d --name ep01-alpine python:3.12-alpine sleep 3600"
  run "docker run -d --name ep01-debian python:3.12-slim-bookworm sleep 3600"
}

scene_01_same_kernel() {
  local id='grep PRETTY_NAME /etc/os-release; uname -r; cat /proc/sys/kernel/random/boot_id'
  run "$id"
  run "docker exec ep01-alpine sh -c '$id'"
  run "docker exec ep01-debian sh -c '$id'"
  run "cat /proc/version"
  run "docker exec ep01-alpine cat /proc/version"
  run "docker exec ep01-debian cat /proc/version"
}

scene_02_namespaces() {
  local ns='for n in /proc/self/ns/*; do readlink $n; done'
  run "paste <($ns) <(docker exec ep01-alpine sh -c '$ns') <(docker exec ep01-debian sh -c '$ns')"

  local view='echo "pid1=$(cat /proc/1/comm) processes=$(ls /proc | grep -c ^[0-9]) interfaces=$(ls /sys/class/net | wc -l)"'
  run "sh -c '$view'"
  run "docker exec ep01-alpine sh -c '$view'"
  run "docker exec ep01-debian sh -c '$view'"

  local modules='wc -l < /proc/modules; cut -d" " -f1 /proc/modules | sort | md5sum'
  run "$modules"
  run "docker exec ep01-alpine sh -c '$modules'"
  run "docker exec ep01-debian sh -c '$modules'"
  run "docker exec ep01-alpine sh -c 'head -3 /proc/modules | cut -d\" \" -f1-3'"

  run "pid=\$(docker inspect -f '{{.State.Pid}}' ep01-alpine); ps -o pid,user,comm -p \$pid; grep NSpid /proc/\$pid/status"
}

scene_03_shared_state() {
  run "docker exec ep01-debian cat /proc/sys/fs/file-nr"
  run "docker exec -d ep01-alpine python3 -c 'import os, time; fds = [os.open(\"/dev/null\", os.O_RDONLY) for _ in range(30000)]; time.sleep(5)'"
  run "sleep 2; docker exec ep01-debian cat /proc/sys/fs/file-nr"
  run "sleep 6; docker exec ep01-debian cat /proc/sys/fs/file-nr"
}

scene_04_seccomp() {
  run "grep Seccomp /proc/self/status"
  run "docker exec ep01-alpine grep Seccomp /proc/self/status"
  run "docker run --rm -v \"\$PWD/syscall_probe.py:/probe.py:ro\" python:3.12-alpine python3 /probe.py"
  run "docker run --rm --security-opt seccomp=unconfined -v \"\$PWD/syscall_probe.py:/probe.py:ro\" python:3.12-alpine python3 /probe.py"
  run "printf '#include <sys/syscall.h>\n' | gcc -E -dM - | grep -c '^#define __NR_'"
}

scene_05_cgroup() {
  run "docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max'"
  run "docker run --rm --memory 64m --memory-swap 64m python:3.12-alpine python3 -c 'data = bytearray(256 * 1024 * 1024); print(\"allocated 256 MiB\")'; echo \"exit code: \$?\""
  run "sudo dmesg | grep -o 'Memory cgroup out of memory: Killed process [0-9]* ([^)]*)' | tail -1"
  run "docker run --rm --pids-limit 16 python:3.12-alpine sh -c 'for i in \$(seq 1 30); do sleep 2 & done; wait; echo done'"
  run "docker run --rm --memory 64m --memory-swap 64m --pids-limit 16 --cpus 0.5 python:3.12-alpine sh -c 'grep MemTotal /proc/meminfo; nproc; uname -r; cat /proc/sys/kernel/random/boot_id'"
  run "grep MemTotal /proc/meminfo; nproc"
}

scene_06_cleanup() {
  run "docker rm -f ep01-alpine ep01-debian"
}

: > "$out/terminal-output.txt"
for scene in 00_setup 01_same_kernel 02_namespaces 03_shared_state 04_seccomp 05_cgroup 06_cleanup; do
  name=${scene//_/-}
  "scene_$scene" | tee "$out/$name.txt"
  {
    printf '===== %s =====\n' "$name"
    cat "$out/$name.txt"
  } >> "$out/terminal-output.txt"
done
