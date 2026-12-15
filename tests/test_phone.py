"""Loopback checks for publishing, pairing and agent dispatch. No real CLI runs."""

from contextlib import ExitStack
import hashlib
import hmac
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/coding-shorts/scripts"))
import phone
import replies
import serve
import setup


class Phone(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.feed = self.root / "library"
        self.feed.mkdir()
        stack.enter_context(patch.dict(os.environ, PATH=str(self.root), HOME=str(self.root), CODEX_HOME=str(self.root),
                                      CLAUDE_CONFIG_DIR=str(self.root)))
        self.options = {}
        for agent in ("codex", "claude"):
            directory = self.root / agent / "app"
            directory.mkdir(parents=True)
            uid = str(uuid.uuid4())
            first = {"cwd": str(directory), "sessionId": uid, "id": uid}
            if agent == "codex":
                record = self.root / f"sessions/2026/01/01/example-{uid}.jsonl"
                first = {"type": "session_meta", "payload": first}
            else:
                record = self.root / f"projects/second/{uid}.jsonl"
            record.parent.mkdir(parents=True)
            record.write_text(json.dumps(first) + "\n")
            bin_dir = self.root / "bin"
            bin_dir.mkdir(exist_ok=True)
            cli = bin_dir / agent
            cli.write_text(f'#!{sys.executable}\nimport json, sys\n'
                           'with open("calls", "a") as out:\n'
                           '    print(json.dumps([sys.argv[1:], sys.stdin.read()]), file=out)\n')
            with cli.open("a") as out:
                out.write('print("Queued message for thread")\n')
            cli.chmod(0o700)
            local = directory / "video"
            local.mkdir()
            (local / "index.html").write_text(
                f'<title>{agent} &amp; App</title><meta name="workspace" content="app">'
                '<main><section><video playsinline muted preload="metadata" src="01.mp4" '
                'aria-label="test"></video></section></main>')
            (local / "01.mp4").write_bytes(agent.encode())
            self.options[agent] = replies.binding(agent, uid, 'Test " <tag>', "", directory)
            phone.stage(local, self.feed, directory, self.options[agent])
        os.environ["PATH"] = str(bin_dir)
        server = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler))
        folder = os.open(self.feed, os.O_RDONLY)
        stack.callback(os.close, folder)
        serve.configure(server, folder, self.feed)
        self.prefix = server.prefix
        self.host = f"127.0.0.1:{server.server_port}"
        self.worker = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .03})
        self.worker.start()
        stack.callback(self.worker.join)
        stack.callback(server.shutdown)
        self.page = self.request("GET", "", 200).decode()
        self.posts = re.findall(r'data-post="([^"]+)"', self.page)

    def request(self, method, name, status, data=None, key="", headers=None):
        body = json.dumps(data, ensure_ascii=False).encode() if data else b""
        opts = {"Origin": "http://" + self.host, "Content-Type": "application/json"}
        if key:
            opts["X-Reels-Signature"] = hmac.new(key.encode(), name.encode() + b"\n" + body,
                                                hashlib.sha256).hexdigest()
        opts.update(headers or {})
        conn = HTTPConnection(self.host, timeout=4)
        try:
            conn.request(method, self.prefix + name, body=body, headers=opts)
            response = conn.getresponse()
            result = response.read()
            self.assertEqual(status, response.status, result[:120])
            return result
        finally:
            conn.close()

    def pair(self):
        invitation = replies.pair_code(self.feed, revoke=False)
        data = {"id": secrets.token_hex(16), "time": int(time.time())}
        self.request("POST", "pair", 200, data, invitation)
        self.request("POST", "pair", 403, data, invitation)
        return replies.sign(invitation, b"device\n" + data["id"].encode())

    def calls(self, agent):
        path = self.root / agent / "app/calls"
        for _ in range(120):
            if path.exists() and path.read_text().endswith("\n"):
                return path.read_text()
            time.sleep(.025)
        self.fail(f"Timed out waiting for {agent}")

    def test_projects_and_media(self):
        self.assertEqual(2, len(set(self.posts)))
        self.assertLess(self.page.index("claude &amp; App"), self.page.index("codex &amp; App"))
        self.assertNotIn("<tag>", self.page)
        self.assertNotIn(str(self.root), self.page)
        for option in self.options.values():
            self.assertNotIn(option["session"], self.page)
        for name in [".projects.json", ".device.json", ".wifi-key", "pair.png", "../", "01.mp4"]:
            self.request("GET", name, 404)
        for post, agent in zip(self.posts, ("claude", "codex")):
            name = post + ".mp4"
            self.assertEqual(self.request("GET", name, 200), agent.encode())
            self.assertEqual(self.request("GET", name, 206, headers={"Range": "bytes=0-1"}), agent[:2].encode())
        self.request("HEAD", "", 200)

    def test_unpaired_and_replay(self):
        msg = {"id": secrets.token_hex(16), "post": self.posts[0], "time": int(time.time()), "message": "Test"}
        self.request("POST", "follow-up", 403, msg)
        self.request("POST", "follow-up", 403, msg, self.prefix)
        key = self.pair()
        self.request("POST", "follow-up", 403, msg, key, {"Origin": "https://elsewhere.test"})
        self.request("POST", "follow-up", 400, dict(msg, time=0), key)
        self.request("POST", "follow-up", 400, dict(msg, cwd="/"), key)
        self.request("POST", "follow-up", 409, dict(msg, post="unlisted"), key)
        self.request("POST", "follow-up", 200, msg, key)
        result = self.request("POST", "follow-up", 200, msg, key)
        self.assertTrue(json.loads(result)["message"])
        self.request("POST", "follow-up", 409, dict(msg, message="Changed"), key)
        replies.pair_code(self.feed, revoke=True)
        self.request("POST", "follow-up", 403, msg, key)
        self.assertEqual(1, len(self.calls("claude").splitlines()))

    def test_exact_session(self):
        key = self.pair()
        for post, agent in zip(self.posts, ("claude", "codex")):
            text = 'Sprawdź płatność 😃\n--help $(echo test)'
            data = {"id": secrets.token_hex(16), "post": post, "message": text, "time": int(time.time())}
            self.request("POST", "follow-up", 200, data, key)
            args, stdin = json.loads(self.calls(agent))
            self.assertIn(self.options[agent]["session"], args)
            if agent == "codex":
                self.assertEqual(["queue", "--thread", self.options[agent]["session"],
                                  "--resume", "--message=" + text], args)
                self.assertEqual("", stdin)
            else:
                self.assertEqual(text, stdin)
                self.assertNotIn(text, args)
        with self.assertRaises(ValueError):
            replies.binding("codex", self.options["codex"]["session"], "", "", self.root / "claude/app")

    def test_project_prompt_mode(self):
        key = self.pair()
        text = "Check retry behavior!\n$100"
        for i, agent in enumerate(("claude", "codex")):
            cwd = self.root / agent / "app"
            setup.set_poteto(cwd, True)
            self.assertNotIn(b'data-mode=', self.request("GET", "", 200))
            harness = ".claude" if agent == "claude" else ".agents"
            marker = cwd / harness / "skills/poteto-mode/SKILL.md"
            marker.parent.mkdir(parents=True)
            marker.write_text("test skill")
            page = self.request("GET", "", 200).decode()
            self.assertEqual(1, page.count('data-mode="poteto-mode"'))
            post = re.findall(r'data-post="([^"]+)"', page)[i]
            data = {"id": secrets.token_hex(16), "post": post, "message": text, "time": int(time.time())}
            self.request("POST", "follow-up", 409, dict(data, post=self.posts[i]), key)
            self.request("POST", "follow-up", 400, dict(data, mode="other"), key)
            self.request("POST", "follow-up", 200, data, key)
            args, stdin = json.loads(self.calls(agent))
            body = stdin if agent == "claude" else args[-1].removeprefix("--message=")
            self.assertTrue(body.startswith("Use /poteto-mode" if agent == "claude" else "$poteto-mode"))
            self.assertTrue(body.endswith("\n\n" + text))
            self.assertEqual(replies.prompt({"mode": "poteto-mode"}, body), body)
            setup.set_poteto(cwd, False)
            self.assertNotIn(b'data-mode=', self.request("GET", "", 200))

    def test_refresh(self):
        key = self.pair()
        cwd = self.root / "codex/app"
        phone.stage(cwd / "video", self.feed, cwd, {})
        page = self.request("GET", "", 200).decode()
        self.assertLess(page.index("codex &amp; App"), page.index("claude &amp; App"))
        self.assertEqual([self.posts[0]], re.findall(r'data-post="([^"]+)"', page))
        self.request("GET", self.posts[1] + ".mp4", 404)
        data = {"id": secrets.token_hex(16), "post": self.posts[1], "message": "Test", "time": int(time.time())}
        self.request("POST", "follow-up", 409, data, key)
        self.assertFalse((cwd / "calls").exists())


if __name__ == "__main__":
    unittest.main()
