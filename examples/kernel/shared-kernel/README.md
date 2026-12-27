# Kernel-Sharing Containers: local measurement

These files produce the output quoted in the [English guide](../../../en/kernel/04-containers-share-kernel.md)
and the [한국어 가이드](../../../ko/kernel/04-containers-share-kernel.md).

## What it does

`measure.sh` starts two containers from different distributions
(`python:3.12-alpine` and `python:3.12-slim-bookworm`) on one Linux host and
compares them with the host:

| Scene | Question |
|---|---|
| `01-same-kernel` | Do the host and both containers report the same kernel release, `/proc/version` and boot ID? |
| `02-namespaces` | Which namespaces differ, what do they hide (processes, interfaces) and what stays visible (kernel modules, the host's view of the container process)? |
| `03-shared-state` | Does one container opening `/dev/null` 30,000 times (30,000 file handles) change `/proc/sys/fs/file-nr` read in the other? |
| `04-seccomp` | Which of five harmless system calls does Docker's default seccomp profile refuse, and what happens with `seccomp=unconfined`? |
| `05-cgroup` | What do memory, PID and CPU limits enforce, and what does the limited container still read from the host kernel? |

`syscall_probe.py` makes the five system calls for scene 04. It asks for IDs
and file descriptors and closes what it opens. The last call,
`unshare(CLONE_NEWUSER)`, moves the probe process to a new user namespace when
it succeeds, and the process then exits. The probe loads no module, mounts
nothing and exploits nothing.

## Run

Requirements: Linux, Docker Engine with cgroup v2, Python images pullable from
Docker Hub, `gcc` with kernel headers for the system call count, and `sudo` for
one read of the kernel log (`dmesg`). No cloud account is needed and no cloud
resource is created.

```bash
cd examples/kernel/shared-kernel
./measure.sh                 # writes results/<UTC date>/
./measure.sh /path/to/output # or choose the directory
```

The script removes the two containers (`ep01-alpine`, `ep01-debian`) when it
exits. The containers' IDs and PIDs, and the numbers of the namespaces each
container has to itself, differ on every run. The boot ID differs on every host and changes when the host reboots, not on every run.

## Recorded run

[results/2026-12-20](results/2026-12-20/) is the run quoted in the guides:
Amazon Linux 2023, kernel `6.18.35-68.127.amzn2023.aarch64`, Docker Engine
25.0.16, runc, cgroup v2.

- `terminal-output.txt` is the whole transcript. `00-setup.txt` to
  `06-cleanup.txt` are the same transcript split by scene.
- `screenshots/` holds six 1920×1080 PNG images for video use. They are typeset
  from the scene text files by `render_screenshots.mjs` with headless Chromium.
  They are not captures of a live terminal window. Each image shows whole
  command-and-output units copied from the transcript.

To render the images again, for example at another size:

```bash
PLAYWRIGHT_CORE=/path/to/node_modules/playwright-core \
CHROMIUM=/path/to/chrome \
node render_screenshots.mjs results/2026-12-20 1080 1920
```

## Scope

This is functional evidence from one local host. It is not a benchmark, not a
security assessment of Docker or of this kernel, and not a statement about any
AWS service.
