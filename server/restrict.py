"""Linux-only syscall allowlist for a preloaded, single-use CPython process."""

import ctypes
import errno
import os
import socket


def restrict():
    lib = ctypes.CDLL("libseccomp.so.2")
    ptr, integer, uint = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
    lib.seccomp_init.argtypes = [uint]
    lib.seccomp_init.restype = ptr
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ptr, uint, integer, uint]
    lib.seccomp_load.argtypes = [ptr]
    lib.seccomp_release.argtypes = [ptr]
    ctx = lib.seccomp_init(0x00050000 | errno.EPERM)
    if not ctx:
        raise RuntimeError("Cannot initialize seccomp")
    try:
        for name in (
            "read write close exit exit_group brk mmap munmap mremap mprotect "
            "madvise futex rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack "
            "getpid gettid clock_gettime gettimeofday getrandom sched_yield "
            "fstat lseek restart_syscall"
        ).split():
            nr = lib.seccomp_syscall_resolve_name(name.encode())
            if nr < 0 or lib.seccomp_rule_add(ctx, 0x7FFF0000, nr, 0):
                raise RuntimeError("Cannot configure seccomp")
        if lib.seccomp_load(ctx):
            raise RuntimeError("Cannot load seccomp")
    finally:
        lib.seccomp_release(ctx)
    # Fail before reading any player code if either operation is permitted.
    for probe in (lambda: os.open("/etc/passwd", os.O_RDONLY), socket.socket):
        try:
            probe()
        except PermissionError:
            continue
        raise RuntimeError("Worker isolation check failed")
