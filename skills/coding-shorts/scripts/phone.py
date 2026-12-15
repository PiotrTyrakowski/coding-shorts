"""Update an approved private Wi-Fi feed with the latest completed run."""

import argparse
import hashlib
import secrets
from contextlib import ExitStack
from http.client import HTTPConnection
from ipaddress import IPv4Address
import os
from pathlib import Path
import shutil
import signal
import subprocess as sp
import sys
import tempfile
import time

sys.dont_write_bytecode = True
import serve
import replies

HERE = Path(__file__).resolve().parent


def wifi():
    if sys.platform == "darwin":
        for interface in ("en0", "en1"):
            result = sp.run(["/usr/sbin/ipconfig", "getifaddr", interface], capture_output=True, text=True)
            if result.returncode == 0:
                return IPv4Address(result.stdout.strip())
    raise ValueError("Supply --host with the computer's private Wi-Fi address")


def stage(run, folder, workspace, route):
    group = hashlib.sha256(os.fsencode(workspace)).hexdigest()[:20]
    name = secrets.token_hex(16)
    with ExitStack() as files, tempfile.TemporaryDirectory(dir=folder) as temp:
        directory = os.open(run, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        files.callback(os.close, directory)
        source, _, _, _, videos, _ = serve.read_run(directory, files)
        tmp = Path(temp)
        for clip, (video, size, *_) in videos.items():
            with (tmp / clip).open("wb") as out:
                shutil.copyfileobj(video, out)
                if out.tell() != size:
                    raise ValueError("Video changed during export")
        (tmp / "index.html").write_text(source, encoding="utf-8")
        with replies.lock(folder, ".feed.lock"):
            projects = serve.catalog(folder)
            old = projects.pop(group, {}).get("run")
            tmp.rename(folder / name)
            entry = {"run": name, "route": route}
            replies.save(folder / ".projects.json", {group: entry, **projects})
            if old and replies.NONCE.fullmatch(old):
                shutil.rmtree(folder / old, ignore_errors=True)


def running(pidfile):
    if not pidfile.is_file():
        return None
    pid = int(pidfile.read_text())
    if pid < 2:
        return None
    cmd = sp.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout
    return pid if f"serve.py {pidfile.parent} --host " in cmd else None


def ready(host, port, path):
    conn = HTTPConnection(str(host), port, timeout=1)
    try:
        conn.request("HEAD", path)
        response = conn.getresponse()
        return response.status == 200 and bool(response.getheader("ETag"))
    except OSError:
        return False
    finally:
        conn.close()


def stop(pidfile):
    pid = running(pidfile)
    if pid:
        os.kill(pid, signal.SIGTERM)
        for _ in range(50):
            if not running(pidfile):
                break
            time.sleep(.05)
    pidfile.unlink(missing_ok=True)


def ensure_server(folder, host, port, path):
    pidfile = folder / ".pid"
    assets = [serve.TEMPLATE, *serve.CLIENT, HERE / "serve.py", HERE / "replies.py"]
    changed = pidfile.exists() and max(f.stat().st_mtime for f in assets) > pidfile.stat().st_mtime
    if not changed and ready(host, port, path):
        return
    stop(pidfile)
    with (folder / ".server.log").open("w") as log:
        proc = sp.Popen([sys.executable, str(HERE / "serve.py"), str(folder), "--host", str(host),
                         "--port", str(port), "--library"], cwd=folder, start_new_session=True,
                        stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=log)
    for _ in range(50):
        if proc.poll() is not None:
            raise ValueError((folder / ".server.log").read_text())
        if ready(host, port, path):
            pidfile.write_text(str(proc.pid))
            return
        time.sleep(.1)
    proc.terminate()
    raise ValueError("Phone feed did not start")


def qr_image(qr, value):
    if sys.platform == "darwin" and shutil.which("swift"):
        if sp.run(["swift", str(HERE / "qr.swift"), str(qr)], input=value.encode()).returncode == 0:
            print(qr)
            return True
    return False


def session(args):
    workspace = Path.cwd().resolve()
    if args.current:
        for agent, var in (("claude", "CLAUDE_CODE_SESSION_ID"), ("codex", "CODEX_THREAD_ID")):
            if os.environ.get(var):
                try:
                    return replies.binding(agent, os.environ[var], args.session_title, "", workspace)
                except ValueError:
                    break
        print("No matching current session. Publishing view-only.", file=sys.stderr)
        return {}
    return replies.binding(args.agent, args.session_id, args.session_title, args.session_url, workspace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", type=Path)
    parser.add_argument("--folder", type=Path, default=Path.home() / ".coding-shorts/phone")
    parser.add_argument("--host", type=IPv4Address)
    parser.add_argument("--port", type=int, default=8742)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--stop", action="store_true", help="Stop sharing all recaps")
    action.add_argument("--pair", action="store_true", help="Replace the paired device with a one-use QR")
    action.add_argument("--unpair", action="store_true", help="Revoke phone access to agents")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--agent", choices=replies.AGENTS)
    mode.add_argument("--current", action="store_true", help="Match the lead agent's session from its environment")
    parser.add_argument("--session-id", default="")
    parser.add_argument("--session-title", default="")
    parser.add_argument("--session-url", default="")
    args = parser.parse_args()
    if args.current and (args.session_id or args.session_url):
        parser.error("Choose --current or explicit session details")
    if (args.stop or args.unpair) and args.run:
        parser.error("Use --stop or --unpair separately from publishing")
    folder = args.folder.expanduser().resolve()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077:
        raise ValueError("Choose a private phone folder with mode 700")
    with replies.lock(folder, ".publish.lock"):
        if args.stop:
            stop(folder / ".pid")
            print("Phone feed stopped")
            return
        if args.unpair:
            replies.pair_code(folder, revoke=True)
            print("Phone access to agents revoked")
            return
        host = args.host or wifi()
        if not any(host in network for network in serve.NETWORKS) or not 1 <= args.port <= 65535:
            parser.error("Choose a private IP and a valid port")
        if args.run:
            stage(args.run, folder, Path.cwd().resolve(), session(args))
        if not serve.catalog(folder):
            parser.error("Choose a completed run directory")
        fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            path = "/" + serve.key(fd) + "/"
        finally:
            os.close(fd)
        ensure_server(folder, host, args.port, path)
        address = str(host)
        if sys.platform == "darwin" and not host.is_loopback:
            name = sp.run(["scutil", "--get", "LocalHostName"], text=True, capture_output=True)
            if name.returncode == 0 and name.stdout.strip():
                address = name.stdout.strip() + ".local"
        link = f"http://{address}:{args.port}{path}"
        print(link)
        if address != str(host):
            print(f"http://{host}:{args.port}{path}")
        qr_image(folder / "open.png", link)
        if args.pair:
            invite = replies.pair_code(folder, revoke=False)
            if not qr_image(folder / "pair.png", link + "#pair=" + invite):
                replies.pair_code(folder, revoke=True)
                raise ValueError("Pairing requires Swift on this Mac to create a private QR")


if __name__ == "__main__":
    try:
        os.umask(0o077)
        main()
    except (OSError, ValueError, sp.SubprocessError) as err:
        sys.exit(f"Could not update phone feed. {err}")
