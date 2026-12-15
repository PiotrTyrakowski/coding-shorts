"""One-device pairing and signed replies to explicitly bound local sessions."""

from contextlib import contextmanager
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import tempfile
import threading
import time
from setup import poteto_available, preference

AGENTS = {
    "codex": ("Codex", r"https://chatgpt\.com/codex/(?:tasks/)?[a-zA-Z0-9_-]+"),
    "claude": ("Claude", r"https://claude\.ai/code/[a-zA-Z0-9_-]+"),
}
UUID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
NONCE = re.compile(r"[a-f0-9]{32}")
DIGEST = re.compile(r"[a-f0-9]{64}")


class Refused(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


@contextmanager
def lock(root, name, shared=False):
    with (root / name).open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        yield


def save(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as file:
        json.dump(data, file)
    os.replace(file.name, path)


def binding(agent, session, title, url, cwd):
    if not agent:
        if session or title or url:
            raise ValueError("Choose --agent codex or claude for this session")
        return {}
    if agent not in AGENTS or not (session or url):
        raise ValueError("Provide the original session UUID or a remote session link")
    if session and not UUID.fullmatch(session):
        raise ValueError("Expected the local session UUID")
    if url and not re.fullmatch(AGENTS[agent][1], url):
        raise ValueError("Expected an HTTPS session link for the selected agent without query parameters")
    result = dict(agent=agent, session=session, title=title[:160], url=url, cwd=str(cwd))
    if session:
        record = session_file(result)
        if not record:
            raise ValueError("Cannot match a local session to this workspace. Check the ID or publish view-only.")
        result["record"] = str(record)
    return result


def session_file(route):
    uid = route["session"]
    root = Path(route["cwd"])
    codex = route["agent"] == "codex"
    if codex:
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        records = (home / "sessions").glob(f"*/*/*/*-{uid}.jsonl")
    else:
        home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        records = (home / "projects").glob(f"*/{uid}.jsonl")
    for record in records:
        if record.is_symlink() or not record.is_file():
            continue
        with record.open("rb") as file:
            for line in file.read(4 * 1024 * 1024).splitlines()[:100]:
                try:
                    row = json.loads(line)
                except ValueError:
                    break
                if codex:
                    if row.get("type") != "session_meta":
                        break
                    row = row["payload"]
                if row.get("id" if codex else "sessionId") == uid and row.get("cwd"):
                    if Path(row["cwd"]).resolve() == root:
                        return record
                    break


def pair_code(root, revoke):
    with lock(root, ".device.lock"):
        (root / "pair.png").unlink(missing_ok=True)
        invite = "" if revoke else secrets.token_hex(32)
        save(root / ".device.json", {"invite": invite})
        return invite


def sign(key, message):
    return hmac.new(key.encode("ascii"), message, hashlib.sha256).hexdigest()


def authenticate(root, action, raw, signature):
    denied = Refused(403, "Scan the pairing QR on your Mac to send.")
    with lock(root, ".device.lock"):
        path = root / ".device.json"
        if not path.exists() or not DIGEST.fullmatch(signature):
            raise denied
        device = json.loads(path.read_bytes())
        key = device.get("invite" if action == "pair" else "key", "")
        if not key or not hmac.compare_digest(sign(key, action.encode() + b"\n" + raw), signature):
            raise denied
        data = json.loads(raw)
        if not isinstance(data, dict) or type(data.get("time")) is not int or abs(time.time() - data["time"]) > 120:
            raise Refused(400, "Check the clock on both devices and try again.")
        if not isinstance(data.get("id"), str) or not NONCE.fullmatch(data["id"]):
            raise Refused(400, "Invalid request ID.")
        if action == "pair":
            if set(data) != {"time", "id"}:
                raise denied
            save(path, {"key": sign(key, b"device\n" + data["id"].encode())})
            (root / "pair.png").unlink(missing_ok=True)
            return
        if action == "status" and set(data) == {"time", "id"}:
            return data
        if set(data) != {"time", "id", "post", "message"} or not isinstance(data["post"], str):
            raise Refused(400, "Invalid follow-up.")
        message = data["message"]
        if not isinstance(message, str) or not 1 <= len(message.strip()) <= 2000 or "\0" in message:
            raise Refused(400, "Write a message up to 2,000 characters.")
        message.encode("utf-8")
        return data


def prompt_mode(route):
    if route.get("session"):
        base = Path(route["cwd"])
        if preference(base).is_file() and poteto_available(base, route["agent"]):
            return "poteto-mode"
    return ""


def prompt(route, message):
    if not route.get("mode") or re.match(r"^\s*(?:Use\s+)?[$/]poteto-mode\b", message, re.I):
        return message
    trigger = "$poteto-mode" if route["agent"] == "codex" else "Use /poteto-mode"
    return f"{trigger}\nFollow the installed poteto-mode skill for this task.\n\n{message}"


def command(route, message):
    agent, uid = route["agent"], route["session"]
    if not UUID.fullmatch(uid) or agent not in AGENTS or str(session_file(route)) != route["record"]:
        raise Refused(409, "This session is no longer available on your Mac.")
    exe = shutil.which(agent)
    if not exe or not os.path.isabs(exe):
        raise Refused(503, f"Could not find {AGENTS[agent][0]} on the Mac.")
    if agent == "claude":
        return [exe, "--print", "--resume", uid]
    return [exe, "queue", "--thread", uid, "--resume", "--message=" + message]


def result(receipt):
    state = json.loads(receipt.read_bytes())
    if state.get("failed"):
        raise Refused(502, "The agent exited with an error. Check the original session before retrying.")
    return {"message": state["message"], "pending": state.get("pending", False)}


def launch(root, route, data):
    uid = route["session"]
    if not uid:
        raise Refused(409, "This short has no local session.")
    receipt = root / (".sent-" + data["id"])
    digest = hashlib.sha256((data["post"] + "\0" + data["message"]).encode()).hexdigest()
    with lock(root, ".send.lock"):
        if receipt.exists():
            if json.loads(receipt.read_bytes())["digest"] != digest:
                raise Refused(409, "Message ID already used.")
            return result(receipt)
        task = prompt(route, data["message"])
        argv = command(route, task)
        codex = route["agent"] == "codex"
        work = (root / (".busy-" + uid)).open("a")
        try:
            fcntl.flock(work, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            work.close()
            raise Refused(409, "This session is busy. Try again when it finishes.")
        save(receipt, dict(digest=digest, pending=True, message="Waiting for the agent…"))
        env = {k: v for k, v in os.environ.items()
               if k not in {"CODEX_THREAD_ID", "CODEX_SESSION_ID", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID",
                            "CODEX_TOOL_CALL_ID", "PWD", "OLDPWD"}}
        try:
            proc = sp.Popen(argv, cwd=route["cwd"], stdin=sp.DEVNULL if codex else sp.PIPE,
                            stdout=sp.PIPE if codex else sp.DEVNULL, stderr=sp.PIPE if codex else sp.DEVNULL,
                            env=env, start_new_session=True, pass_fds=(work.fileno(),))
        except OSError:
            work.close()
            receipt.unlink()
            raise Refused(503, "Could not start the agent on your Mac.")

    def finish():
        with work:
            try:
                out, err = proc.communicate(None if codex else task.encode(),
                                            timeout=30 if codex else None)
            except sp.TimeoutExpired:
                proc.kill()
                proc.communicate()
                save(receipt, dict(digest=digest, failed=True))
                return
            if proc.returncode:
                save(receipt, dict(digest=digest, failed=True))
                return
            if codex:
                if b"could not resume" in err.lower() or b"failed to resume" in err.lower():
                    message = "Queued. Open the thread on your Mac to resume."
                elif b"queued" in (out + err).lower():
                    message = "Queued in Codex."
                else:
                    message = "Delivery unclear. Check Codex before retrying."
            else:
                message = "Claude finished. Open the session to see the result."
            save(receipt, dict(digest=digest, message=message))

    worker = threading.Thread(target=finish, daemon=True)
    worker.start()
    worker.join(timeout=3 if codex else .6)
    return result(receipt)
