"""Share a rendered Coding Shorts feed over local Wi-Fi."""

import argparse
import errno
from contextlib import ExitStack, nullcontext
import hashlib
import html
import threading
import replies
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address, IPv4Network
import os
from pathlib import Path
import re
import secrets
import stat
import sys

TEMPLATE = Path(__file__).resolve().parents[1] / "assets/feed.html"
CLIENT = [TEMPLATE.parent / name for name in ("vendor/sha256.min.js", "pair.js")]
NETWORKS = [IPv4Network(n) for n in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
SECTION = re.compile(r'<section><video (data-silent )?playsinline muted preload="metadata" '
                     r'(poster="data:image/jpeg;base64,[A-Za-z0-9+/]+=*" )?'
                     r'src="([0-9]{2,}\.mp4)" aria-label="([^"<>]*)"></video></section>')


def run_file(folder, name, mode="rb"):
    def opener(path, flags):
        return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=folder)

    file = open(name, mode, opener=opener)
    info = os.fstat(file.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        file.close()
        raise ValueError(f"Expected a regular file for {name}")
    return file


def key(folder):
    try:
        with run_file(folder, ".wifi-key", "xb") as file:
            token = secrets.token_urlsafe(32)
            file.write(token.encode())
            return token
    except FileExistsError:
        with run_file(folder, ".wifi-key") as file:
            info = os.fstat(file.fileno())
            token = file.read(64).decode("ascii").strip()
            if info.st_uid != os.getuid() or info.st_mode & 0o077 or not re.fullmatch(r"[\w-]{43}", token):
                raise ValueError("Invalid or non-private .wifi-key")
            return token


def read_run(folder, files):
    with run_file(folder, "index.html") as index:
        source = index.read().decode()
    project = re.search(r"<title>([^<>]+)</title>", source)
    workspace = re.search(r'<meta name="workspace" content="([^"<>]*)">', source)
    photos = re.search(r'<script type="application/json" id="slides">([^<>]*)</script>', source)
    main = re.search(r"<main>(.*?)</main>", source, re.S)
    if not project or not main or not main[1]:
        raise ValueError("Render a feed first")

    slides = json.loads(photos[1]) if photos else {}
    if not isinstance(slides, dict):
        raise ValueError("Invalid photo album")
    videos = {}
    version = hashlib.sha256(source.encode())
    for i, line in enumerate(main[1].split("\n"), 1):
        match = SECTION.fullmatch(line)
        if not match or match[3] != f"{i:02d}.mp4":
            raise ValueError("Invalid video entry in index.html")
        silent, poster, name, title = match.groups()
        video = files.enter_context(run_file(folder, name))
        info = os.fstat(video.fileno())
        if not info.st_size:
            raise ValueError(f"Empty video {name}")
        version.update(f"{info.st_ino}:{info.st_mtime_ns}:{info.st_size}\n".encode())
        videos[name] = video, info.st_size, silent or "", poster or "", title
    return (source, html.unescape(project[1]), html.unescape(workspace[1]) if workspace else "",
            slides, videos, version.hexdigest())


def catalog(root):
    path = root / ".projects.json"
    return json.loads(path.read_bytes()) if path.exists() else {}


def build(folder, prefix, template, projects):
    videos, sections, routes, albums = {}, [], {}, {}
    heading = None
    version = hashlib.sha256(template.encode())
    for group, entry in projects.items():
        run, route = entry["run"], entry["route"]
        with ExitStack() as files:
            directory = folder
            if run:
                if not replies.NONCE.fullmatch(run):
                    raise ValueError("Invalid run")
                directory = os.open(run, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=folder)
                files.callback(os.close, directory)
            _, project, workspace, slides, clips, stamp = read_run(directory, files)
            heading = heading or (project, workspace)
            mode = route.get("mode", "")
            version.update((stamp + run + mode).encode())
            info = {"group": group, "project": project, "workspace": workspace}
            if route:
                info.update({"agent": replies.AGENTS[route["agent"]][0], "mode": mode,
                             "session-title": route["title"], "session-url": route["url"]})
            for name, (_, size, silent, poster, title) in clips.items():
                filename = f"{run}-{name}" if run else name
                if route.get("session"):
                    post = filename[:-4] + ("-p" if mode else "")
                    routes[post] = route
                    info["post"] = post
                if name in slides:
                    albums[filename] = slides[name]
                src = prefix + filename
                videos[src] = (run, name, size)
                attrs = "".join(f' data-{k}="{html.escape(v)}"' for k, v in info.items() if v)
                sections.append(f'<section{attrs}><video {silent}playsinline muted preload="metadata" '
                                f'{poster}src="{src}" aria-label="{title}"></video></section>')
    if not heading:
        raise ValueError("No recaps")
    page = template.replace("<!--PROJECT-->", html.escape(heading[0]))
    page = page.replace("<!--WORKSPACE-->", html.escape(heading[1])).replace("<!--REELS-->", "\n".join(sections))
    payload = json.dumps(albums, separators=(",", ":")).replace("<", r"\u003c")
    page = page.replace("<!--SLIDES-->", payload)
    page = page.replace("<head>", f'<head><meta name="feed-version" content="{version.hexdigest()}">')
    return page.encode(), videos, f'"{version.hexdigest()}"', routes


def snapshot(server):
    if not server.library:
        return build(server.folder, server.prefix, server.template, {"": {"run": "", "route": {}}})
    with server.cache_lock:
        projects = catalog(server.library)
        for entry in projects.values():
            route = entry["route"]
            if route:
                route["mode"] = replies.prompt_mode(route)
        stamp = tuple((entry["run"], entry["route"].get("mode")) for entry in projects.values())
        if server.stamp != stamp:
            server.snapshot = build(server.folder, server.prefix, server.template, projects)
            server.stamp = stamp
        return server.snapshot


def configure(server, folder, library):
    server.folder = folder
    server.library = library
    server.cache_lock = threading.Lock()
    server.stamp = None
    server.prefix = f"/{key(folder)}/"
    server.template = TEMPLATE.read_text(encoding="utf-8")
    if library:
        js = "\n".join(path.read_text() for path in CLIENT)
        server.template = server.template.replace("</head>", f"<script>{js}</script></head>")
    snapshot(server)


def byte_range(header, size):
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", header, re.I)
    if not match or not (match[1] or match[2]):
        return None
    start, end = match.groups()
    if not start:
        return (max(0, size - int(end)), size - 1) if int(end) else None
    first = int(start)
    last = min(int(end), size - 1) if end else size - 1
    return (first, last) if first <= last else None


class Handler(BaseHTTPRequestHandler):
    timeout = 12

    def log_message(self, *args):
        pass  # Keep the private URL out of access logs.

    def end_headers(self):
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; media-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        super().end_headers()

    def do_GET(self):
        prefix = self.server.prefix
        if not self.path.startswith(prefix):
            return self.send_error(404)
        root = self.server.library
        with ExitStack() as files:
            try:
                with replies.lock(root, ".feed.lock", shared=True) if root else nullcontext():
                    page, videos, version, _ = snapshot(self.server)
                    if self.path in videos:
                        run, name, size = videos[self.path]
                        folder = self.server.folder
                        if run:
                            folder = os.open(run, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=folder)
                            files.callback(os.close, folder)
                        video = files.enter_context(run_file(folder, name))
                    elif self.path != prefix:
                        return self.send_error(404)
            except (OSError, ValueError):
                return self.send_error(404)
            if self.path != prefix:
                return self.send_video(video, size)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("ETag", version)
            self.end_headers()
            if self.command == "GET":
                self.wfile.write(page)

    do_HEAD = do_GET

    def do_POST(self):
        root = self.server.library
        action = self.path.removeprefix(self.server.prefix)
        if not root or action not in ("pair", "follow-up", "status") or not self.path.startswith(self.server.prefix):
            return self.send_error(404)
        try:
            if (self.headers.get("Origin") != "http://" + self.headers.get("Host", "") or
                    self.headers.get_content_type() != "application/json" or "Transfer-Encoding" in self.headers):
                raise replies.Refused(403, "Use the original feed on your phone.")
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                raise replies.Refused(413, "Check the message length.")
            raw = self.rfile.read(size)
            data = replies.authenticate(root, action, raw, self.headers.get("X-Reels-Signature", ""))
            response = {"message": "Paired."}
            if action == "status":
                receipt = root / (".sent-" + data["id"])
                if not receipt.exists():
                    raise replies.Refused(404, "Delivery could not be confirmed.")
                response = replies.result(receipt)
            if action == "follow-up":
                with replies.lock(root, ".feed.lock", shared=True):
                    route = snapshot(self.server)[3].get(data["post"])
                    if not route:
                        raise replies.Refused(409, "This short has been replaced. Refresh before sending.")
                    response = replies.launch(root, route, data)
            self.respond(200, response)
        except replies.Refused as error:
            self.respond(error.status, {"error": str(error)})
        except (ValueError, KeyError, TypeError, RecursionError):
            self.respond(400, {"error": "Invalid request."})
        except OSError:
            self.respond(503, {"error": "Check the agent and workspace on your Mac."})

    def respond(self, status, result):
        body = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_video(self, video, size):
        ranges = self.headers.get_all("Range", [])
        bounds = byte_range(",".join(ranges), size) if ranges else (0, size - 1)
        if not bounds:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        first, last = bounds
        self.send_response(206 if ranges else 200)
        if ranges:
            self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(last - first + 1))
        self.end_headers()
        if self.command == "GET":
            try:
                self.connection.sendfile(video, first, last - first + 1)
            except OSError as error:
                if error.errno not in (errno.EPIPE, errno.ECONNRESET, errno.ENOTCONN, errno.ETIMEDOUT):
                    raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--host", type=IPv4Address, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8742)
    parser.add_argument("--library", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not any(args.host in network for network in NETWORKS):
        parser.error("Use a private LAN or loopback IPv4 address")
    if not 0 <= args.port <= 65535:
        parser.error("Invalid port")
    with ThreadingHTTPServer((str(args.host), args.port), Handler) as server, ExitStack() as files:
        server.folder = os.open(args.run, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        files.callback(os.close, server.folder)
        configure(server, server.folder, args.run if args.library else None)
        print(f"http://{args.host}:{server.server_port}{server.prefix}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    try:
        os.umask(0o077)
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as error:
        sys.exit(f"Could not share the recap. {error}")
