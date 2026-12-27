#!/usr/bin/env python3
"""Call a few harmless system calls and print what the kernel answers.

The probe asks for IDs and file descriptors, closes what it opens and may enter
a new user namespace. It loads no module, mounts nothing and exploits nothing.
Run it in a container with the default seccomp profile and again with
seccomp=unconfined, then compare the two outputs.
"""

import ctypes
import errno
import os
import platform

# System call numbers differ per CPU architecture.
SYSCALLS = {
    "aarch64": {"keyctl": 219, "io_uring_setup": 425, "userfaultfd": 282, "unshare": 97},
    "x86_64": {"keyctl": 250, "io_uring_setup": 425, "userfaultfd": 323, "unshare": 272},
}

KEYCTL_GET_KEYRING_ID = 0
KEY_SPEC_SESSION_KEYRING = -3
UFFD_USER_MODE_ONLY = 1
CLONE_NEWUSER = 0x10000000

libc = ctypes.CDLL(None, use_errno=True)
libc.syscall.restype = ctypes.c_long


def raw_syscall(number, *args):
    """Return (result, errno_name) for one raw system call."""
    ctypes.set_errno(0)
    result = libc.syscall(ctypes.c_long(number), *args)
    if result == -1:
        code = ctypes.get_errno()
        return result, errno.errorcode.get(code, str(code))
    return result, None


def report(label, result, error, close_fd=False):
    if error:
        print(f"{label:<34} -> {error} ({os.strerror(getattr(errno, error))})")
        return
    print(f"{label:<34} -> ok ({result})")
    if close_fd:
        os.close(result)


def seccomp_mode():
    with open("/proc/self/status", encoding="ascii") as status:
        for line in status:
            if line.startswith("Seccomp:"):
                return line.split()[1]
    return "?"


def main():
    arch = platform.machine()
    numbers = SYSCALLS.get(arch)
    if numbers is None:
        raise SystemExit(f"unsupported architecture: {arch}")

    print(f"arch={arch} kernel={os.uname().release} Seccomp={seccomp_mode()}")

    report("getpid()", os.getpid(), None)

    result, error = raw_syscall(
        numbers["keyctl"],
        ctypes.c_long(KEYCTL_GET_KEYRING_ID),
        ctypes.c_long(KEY_SPEC_SESSION_KEYRING),
        ctypes.c_long(0),
    )
    report("keyctl(KEYCTL_GET_KEYRING_ID)", result, error)

    params = ctypes.create_string_buffer(120)  # zeroed struct io_uring_params
    result, error = raw_syscall(numbers["io_uring_setup"], ctypes.c_long(1), params)
    report("io_uring_setup(1)", result, error, close_fd=True)

    result, error = raw_syscall(
        numbers["userfaultfd"], ctypes.c_long(os.O_CLOEXEC | UFFD_USER_MODE_ONLY)
    )
    report("userfaultfd(UFFD_USER_MODE_ONLY)", result, error, close_fd=True)

    # Last, because a successful call moves this process to a new user namespace.
    result, error = raw_syscall(numbers["unshare"], ctypes.c_long(CLONE_NEWUSER))
    report("unshare(CLONE_NEWUSER)", result, error)


if __name__ == "__main__":
    main()
