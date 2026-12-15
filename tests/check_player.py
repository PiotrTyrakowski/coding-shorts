"""Run from the repo root with Chrome and Node's playwright-core installed."""

import json
import os
from pathlib import Path
import shutil
import subprocess

from test_phone import Phone, phone, replies


def check():
    case = Phone()
    env = os.environ.copy()
    try:
        case.setUp()
        for agent in ("codex", "claude"):
            workspace = case.root / agent / "app"
            shutil.copyfile("skills/coding-shorts/assets/guide.mp4", workspace / "video/01.mp4")
            phone.stage(workspace / "video", case.feed, workspace, case.options[agent])
        invite = replies.pair_code(case.feed, False)
        url = f"http://{case.host}{case.prefix}"
        script = Path(__file__).with_suffix(".cjs")
        with subprocess.Popen(["node", str(script)], env=env, text=True, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as browser:
            print(json.dumps([url, invite]), file=browser.stdin, flush=True)
            for request in browser.stdout:
                if request.strip() in ("codex", "claude"):
                    agent = request.strip()
                    workspace = case.root / agent / "app"
                    phone.stage(workspace / "video", case.feed, workspace, case.options[agent])
                    print("updated", file=browser.stdin, flush=True)
                else:
                    print(request.strip())
            if browser.wait():
                raise RuntimeError("Browser test failed")
        for agent in ("codex", "claude"):
            assert not (case.root / agent / "app/calls").exists()
    finally:
        case.doCleanups()


if __name__ == "__main__":
    check()
