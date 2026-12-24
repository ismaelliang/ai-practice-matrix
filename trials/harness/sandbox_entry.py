#!/usr/bin/env python3
"""Namespace sandbox launcher and in-namespace entry point.

Launched by isolation.py as `python3 sandbox_entry.py`. Reads a JSON config
from stdin, then:

1. forks: the child creates a user namespace with unshare(2), the parent maps
   a single uid/gid (inside 1000 -> the caller's uid/gid) so the agent runs as
   a non-root uid inside the namespace (the Claude Code CLI refuses
   bypassPermissions as root);
2. the child namespace process creates mount, network and PID namespaces and
   forks the PID-1 sandbox process;
3. the PID-1 process builds a minimal read-only root filesystem with only the
   fresh task sandbox writable at /workspace, fresh /proc, loopback-only
   network, an optional allowlisted relay process to the model API host,
   pivots into the new root and execs the agent command.

Errors before exec are printed to stderr prefixed with "[isolation]" and exit
125 so the caller can distinguish setup failures from agent exits.
"""

import ctypes
import fcntl
import json
import os
import signal
import socket
import struct
import sys
import threading

CLONE_NEWUSER = 0x10000000
CLONE_NEWNS = 0x00020000
CLONE_NEWPID = 0x20000000
CLONE_NEWNET = 0x40000000
MS_BIND = 4096
MS_REC = 16384
MS_PRIVATE = 1 << 18
MS_REMOUNT = 32
MS_RDONLY = 1
MNT_DETACH = 2
_SIOCGIFFLAGS = 0x8913
_SIOCSIFFLAGS = 0x8914
_IFF_UP = 0x1
_IFF_RUNNING = 0x40
SETUP_ERROR_EXIT = 125
INSIDE_UID = 1000
INSIDE_GID = 1000


class SetupError(Exception):
    pass


def _libc():
    libc = ctypes.CDLL("libc.so.6", use_errno=True)
    libc.mount.argtypes = [
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_char_p,
        ctypes.c_ulong,
        ctypes.c_char_p,
    ]
    libc.mount.restype = ctypes.c_int
    libc.pivot_root.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    libc.pivot_root.restype = ctypes.c_int
    libc.umount2.argtypes = [ctypes.c_char_p, ctypes.c_int]
    libc.umount2.restype = ctypes.c_int
    libc.unshare.argtypes = [ctypes.c_int]
    libc.unshare.restype = ctypes.c_int
    return libc


LIBC = _libc()


def _check(rc, what):
    if rc != 0:
        errno = ctypes.get_errno()
        raise SetupError("%s failed: %s" % (what, os.strerror(errno)))


def mount(source, target, fstype=None, flags=0, data=None):
    _check(
        LIBC.mount(
            source.encode() if source else None,
            target.encode(),
            fstype.encode() if fstype else None,
            flags,
            data.encode() if data else None,
        ),
        "mount(%s -> %s)" % (source, target),
    )


def bind_readonly(source, target):
    if os.path.isdir(source):
        os.makedirs(target, exist_ok=True)
    else:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "a"):
            pass
    mount(source, target, None, MS_BIND | MS_REC)
    mount(None, target, None, MS_BIND | MS_REMOUNT | MS_RDONLY | MS_REC)


def bring_loopback_up():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        ifreq = struct.pack("16sH22s", b"lo", 0, b"")
        current = fcntl.ioctl(sock.fileno(), _SIOCGIFFLAGS, ifreq)
        flags = struct.unpack("16sH22s", current)[1]
        fcntl.ioctl(
            sock.fileno(),
            _SIOCSIFFLAGS,
            struct.pack("16sH22s", b"lo", flags | _IFF_UP | _IFF_RUNNING, b""),
        )
    finally:
        sock.close()


def _pump(src, dst):
    try:
        while True:
            chunk = src.recv(65536)
            if not chunk:
                break
            dst.sendall(chunk)
    except OSError:
        pass
    try:
        dst.shutdown(socket.SHUT_WR)
    except OSError:
        pass


def _bridge(client, upstream):
    forward = threading.Thread(target=_pump, args=(upstream, client), daemon=True)
    forward.start()
    _pump(client, upstream)
    forward.join(timeout=120)
    for sock in (client, upstream):
        try:
            sock.close()
        except OSError:
            pass


class _Relay:
    """Loopback listener inside the network namespace.

    Each accepted TCP connection asks the host broker (over a Unix socket opened
    before pivot_root) for a connected upstream socket and splices bytes. The
    broker only connects to the configured model API host:port.
    """

    def __init__(self, control_socket, target_host, target_port):
        self.control = control_socket
        self.target_host = target_host
        self.target_port = int(target_port)
        self.control_lock = threading.Lock()

    def serve(self, listener):
        while True:
            try:
                client, _ = listener.accept()
            except OSError:
                return
            try:
                with self.control_lock:
                    self.control.sendall(
                        ("CONNECT %s:%d\n" % (self.target_host, self.target_port)).encode()
                    )
                    _message, ancillary, _flags, _address = self.control.recvmsg(
                        256, socket.CMSG_SPACE(4)
                    )
                upstream_fd = None
                for level, kind, data in ancillary:
                    if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                        upstream_fd = struct.unpack("i", data[:4])[0]
                if upstream_fd is None:
                    client.close()
                    continue
                os.set_blocking(upstream_fd, True)
                upstream = socket.socket(fileno=upstream_fd)
                upstream.setblocking(True)
                threading.Thread(target=_bridge, args=(client, upstream), daemon=True).start()
            except Exception:
                try:
                    client.close()
                except OSError:
                    pass


def _prepare_root(config):
    newroot = config["newroot"]
    os.makedirs(newroot, exist_ok=True)
    mount(None, "/", None, MS_REC | MS_PRIVATE)
    mount("tmpfs", newroot, "tmpfs", 0, "size=256m,mode=755")

    for directory in ("usr", "etc", "proc", "dev", "tmp", "run", "workspace", "home/agent"):
        os.makedirs(os.path.join(newroot, directory), exist_ok=True)
    for link, target in (
        ("bin", "usr/bin"),
        ("lib", "usr/lib"),
        ("lib64", "usr/lib64"),
        ("sbin", "usr/sbin"),
    ):
        os.symlink(target, os.path.join(newroot, link))
    bind_readonly("/usr", os.path.join(newroot, "usr"))

    etc = os.path.join(newroot, "etc")
    for name in (
        "ssl",
        "ca-certificates",
        "alternatives",
        "ld.so.cache",
        "localtime",
        "mime.types",
        "services",
        "protocols",
        "gitconfig",
    ):
        source = os.path.join("/etc", name)
        if os.path.exists(source):
            bind_readonly(source, os.path.join(etc, name))

    host_lines = ["127.0.0.1 localhost"]
    hosts = config.get("hosts") or {}
    for hostname in sorted(hosts):
        host_lines.append("%s %s" % (hosts[hostname], hostname))
    with open(os.path.join(etc, "hosts"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(host_lines) + "\n")
    with open(os.path.join(etc, "resolv.conf"), "w", encoding="utf-8") as handle:
        handle.write("")
    with open(os.path.join(etc, "nsswitch.conf"), "w", encoding="utf-8") as handle:
        handle.write("hosts: files\npasswd: files\ngroup: files\n")
    with open(os.path.join(etc, "passwd"), "w", encoding="utf-8") as handle:
        handle.write(
            "root:x:0:0:root:/root:/bin/sh\n"
            "agent:x:%d:%d:Trial agent:/home/agent:/bin/bash\n" % (INSIDE_UID, INSIDE_GID)
        )
    with open(os.path.join(etc, "group"), "w", encoding="utf-8") as handle:
        handle.write("root:x:0:\nagent:x:%d:\n" % INSIDE_GID)
    with open(os.path.join(etc, "hostname"), "w", encoding="utf-8") as handle:
        handle.write("trial-sandbox\n")

    dev = os.path.join(newroot, "dev")
    mount("tmpfs", dev, "tmpfs", 0, "size=8m,mode=755")
    for name in ("null", "zero", "full", "random", "urandom"):
        source = os.path.join("/dev", name)
        if os.path.exists(source):
            target = os.path.join(dev, name)
            with open(target, "a"):
                pass
            mount(source, target, None, MS_BIND)
    os.makedirs(os.path.join(dev, "shm"), exist_ok=True)
    os.symlink("/proc/self/fd", os.path.join(dev, "fd"))
    for name, target in (
        ("stdin", "/proc/self/fd/0"),
        ("stdout", "/proc/self/fd/1"),
        ("stderr", "/proc/self/fd/2"),
    ):
        os.symlink(target, os.path.join(dev, name))

    mount("tmpfs", os.path.join(newroot, "tmp"), "tmpfs", 0, "size=64m,mode=1777")

    for extra in config.get("extra_ro_paths", []):
        extra = os.path.abspath(extra)
        if extra in ("/", "/home", "/home/lyc", "/tmp", "/etc", "/proc", "/dev", "/var", "/run"):
            raise SetupError("refusing to bind broad host path read-only: %s" % extra)
        target = os.path.join(newroot, extra.lstrip("/"))
        if not os.path.exists(extra):
            continue
        bind_readonly(extra, target)

    workspace = config["workspace"]
    if not os.path.isdir(workspace):
        raise SetupError("workspace does not exist: %s" % workspace)
    mount(workspace, os.path.join(newroot, "workspace"), None, MS_BIND | MS_REC)

    mount("proc", os.path.join(newroot, "proc"), "proc", 0)


def _serve_relay_child(relay, listener):
    try:
        relay.serve(listener)
    except Exception:
        pass
    os._exit(0)


def _run_inside(config):
    """Runs as PID 1 in the new user/mount/net/pid namespaces."""
    _prepare_root(config)

    bring_loopback_up()
    relay_cfg = config.get("relay")
    relay = None
    listener = None
    if relay_cfg:
        control = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        control.connect(relay_cfg["control_socket"])
        relay = _Relay(control, relay_cfg["host"], relay_cfg["port"])
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", relay.target_port))
        listener.listen(64)

    newroot = config["newroot"]
    os.chdir(newroot)
    oldroot = os.path.join(newroot, "oldroot")
    os.makedirs(oldroot, exist_ok=True)
    _check(LIBC.pivot_root(newroot.encode(), oldroot.encode()), "pivot_root")
    os.chdir("/")
    _check(LIBC.umount2(b"/oldroot", MNT_DETACH), "umount oldroot")
    try:
        os.rmdir("/oldroot")
    except OSError:
        pass

    if relay is not None:
        relay_pid = os.fork()
        if relay_pid == 0:
            _serve_relay_child(relay, listener)
        try:
            listener.close()
        except OSError:
            pass
        try:
            relay.control.close()
        except OSError:
            pass

    cwd = config.get("cwd", "/workspace")
    os.chdir(cwd)
    try:
        devnull = os.open("/dev/null", os.O_RDONLY)
        os.dup2(devnull, 0)
        os.close(devnull)
    except OSError:
        pass

    command = config["command"]
    env = config["env"]
    try:
        os.execve(command[0], command, env)
    except OSError as exc:
        raise SetupError("failed to exec %s: %s" % (command[0], exc))


def _exit_code_from_status(status):
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return 1


def _fail(message):
    sys.stderr.write("[isolation] %s\n" % message)
    sys.stderr.flush()
    os._exit(SETUP_ERROR_EXIT)


def _write_id_map(pid, name, text):
    with open("/proc/%d/%s" % (pid, name), "w", encoding="utf-8") as handle:
        handle.write(text)


def main():
    try:
        config = json.loads(sys.stdin.read())
    except Exception as exc:
        _fail("failed to read config: %s" % exc)
    ready_read, ready_write = os.pipe()
    go_read, go_write = os.pipe()
    child = os.fork()
    if child == 0:
        os.close(ready_read)
        os.close(go_write)
        try:
            _check(LIBC.unshare(CLONE_NEWUSER), "unshare(CLONE_NEWUSER)")
            os.write(ready_write, b"1")
            os.close(ready_write)
            if os.read(go_read, 1) != b"1":
                raise SetupError("parent did not release user namespace")
            os.close(go_read)
            _check(
                LIBC.unshare(CLONE_NEWNS | CLONE_NEWNET | CLONE_NEWPID),
                "unshare(CLONE_NEWNS|CLONE_NEWNET|CLONE_NEWPID)",
            )
            grandchild = os.fork()
            if grandchild == 0:
                try:
                    _run_inside(config)
                except SetupError as exc:
                    _fail(str(exc))
                except Exception as exc:
                    _fail("unexpected setup error: %r" % (exc,))
                os._exit(SETUP_ERROR_EXIT)
            _, status = os.waitpid(grandchild, 0)
            os._exit(_exit_code_from_status(status))
        except SetupError as exc:
            _fail(str(exc))
        except Exception as exc:
            _fail("unexpected launcher error: %r" % (exc,))
    os.close(ready_write)
    os.close(go_read)
    if os.read(ready_read, 1) != b"1":
        os.close(ready_read)
        _, status = os.waitpid(child, 0)
        _fail("child failed before creating user namespace (exit %d)" % _exit_code_from_status(status))
    os.close(ready_read)
    euid = os.geteuid()
    egid = os.getegid()
    try:
        _write_id_map(child, "setgroups", "deny\n")
        _write_id_map(child, "uid_map", "%d %d 1\n" % (INSIDE_UID, euid))
        _write_id_map(child, "gid_map", "%d %d 1\n" % (INSIDE_GID, egid))
    except OSError as exc:
        try:
            os.kill(child, signal.SIGKILL)
        except OSError:
            pass
        os.waitpid(child, 0)
        _fail("failed to write uid/gid map: %s" % exc)
    os.write(go_write, b"1")
    os.close(go_write)
    _, status = os.waitpid(child, 0)
    os._exit(_exit_code_from_status(status))


if __name__ == "__main__":
    main()
