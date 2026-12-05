"""Preview the site on this PC and edit it with the admin page, without deploying.

    python -X utf8 tools/serve.py          # then open http://localhost:8000/

- Builds the site into public/ and serves it at http://localhost:8000/
- The admin page is at http://localhost:8000/admin/ . On this PC it offers
  "이 PC에서 편집": saving writes the files in content/ directly (nothing is
  pushed to GitHub; commit the changes yourself when you are happy).
- Whenever a file in content/, admin/, assets/ or build.py changes, the site is
  rebuilt and the admin page reloads its preview.

Security: the server listens on 127.0.0.1 only. Writing needs a random token
that is put into the admin page this server sends, so other websites open in the
same browser cannot change files; requests for any other host name are refused.
Only files inside content/ with ordinary content extensions can be written.
"""
import functools
import http.server
import json
import re
import secrets
import socketserver
import subprocess
import sys
import threading
import time
from base64 import b64decode
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
CONTENT = ROOT / "content"
WATCH = [ROOT / "content", ROOT / "admin", ROOT / "assets", ROOT / "sitegen", ROOT / "build.py"]
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
TOKEN = secrets.token_urlsafe(32)
HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
WRITABLE = re.compile(r"content/(?:[\w가-힣.-]+/)*[\w가-힣-][\w가-힣.-]*\.(?:md|json|webp|jpe?g|png|gif|mp4|pdf)", re.IGNORECASE)
MAX_BODY = 200 * 1024 * 1024

state = {"version": 0, "building": False, "error": ""}
build_lock = threading.Lock()


def snapshot():
    found = {}
    for path in WATCH:
        try:
            files = [path] if path.is_file() else list(path.rglob("*"))
        except OSError:  # a folder vanished mid-walk (Drive sync, git checkout); look again next tick
            continue
        for file in files:
            try:
                if file.is_file() and not file.name.endswith(".tmp"):
                    stat = file.stat()
                    found[file] = (stat.st_mtime_ns, stat.st_size)
            except OSError:
                continue
    return found


def rebuild():
    """Run build.py in a fresh process so changes to build.py and sitegen/ take effect too."""
    with build_lock:
        state["building"] = True
        started = time.time()
        result = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "build.py")], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        state["building"] = False
        state["version"] += 1
        if result.returncode == 0:
            state["error"] = ""
            print(f"[미리보기] 다시 만들었습니다 ({time.time() - started:.0f}초).", flush=True)
        else:  # show the reason and keep serving the last good build
            state["error"] = (result.stderr.strip().splitlines() or ["알 수 없는 오류"])[-1]
            print(f"[미리보기] 빌드 실패: {state['error']}", flush=True)


def watch():
    last = snapshot()
    while True:
        time.sleep(1.0)
        current = snapshot()
        if current != last:
            time.sleep(0.8)  # let the editor finish writing every file of the save
            last = snapshot()
            try:
                rebuild()
            except Exception as error:  # the watcher thread must survive a failed build
                state["building"] = False
                print(f"[미리보기] 다시 만들지 못했습니다: {error}", flush=True)


def content_path(path):
    """Absolute path of a writable content file, or None when the path is not allowed."""
    path = path.replace("\\", "/")
    if not WRITABLE.fullmatch(path) or any(part in ("", ".", "..") for part in path.split("/")):
        return None
    target = (ROOT / path).resolve()
    return target if target.is_relative_to(CONTENT.resolve()) else None


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".yml": "text/yaml", ".webp": "image/webp", ".mjs": "text/javascript"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass

    # ------------------------------------------------------------ helpers
    def host_ok(self):
        return self.headers.get("Host", "") in HOSTS

    def token_ok(self):
        return secrets.compare_digest(self.headers.get("X-AIV-Token", ""), TOKEN)

    def reply(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ------------------------------------------------------------ routes
    def do_GET(self):
        if not self.host_ok():
            return self.send_error(403)
        url = urlsplit(self.path)
        if url.path in ("/admin/", "/admin/index.html"):
            return self.admin_page()
        if url.path.startswith("/__admin/file/"):
            return self.content_file(unquote(url.path[len("/__admin/file/"):]))
        if url.path == "/__admin/api/status":
            return self.reply(200, state)
        if url.path == "/__admin/api/tree":
            if not self.token_ok():
                return self.reply(403, {"error": "token"})
            files = [
                {"path": file.relative_to(ROOT).as_posix(), "size": file.stat().st_size}
                for file in sorted(CONTENT.rglob("*")) if file.is_file() and not file.name.endswith(".tmp")
            ]
            return self.reply(200, {"files": files})
        return super().do_GET()

    def admin_page(self):
        page = (PUBLIC / "admin" / "index.html").read_text(encoding="utf-8")
        page = page.replace('<meta name="aiv-local" content="">', f'<meta name="aiv-local" content="{TOKEN}">', 1)
        data = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def content_file(self, path):
        """Original files from content/ (for previews in the admin page). Only for this site's own pages."""
        if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
            return self.send_error(403)
        target = content_path(path)
        if not target or not target.is_file():
            return self.send_error(404)
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(str(target)))
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if not self.host_ok() or urlsplit(self.path).path != "/__admin/api/commit":
            return self.send_error(403)
        if not self.token_ok() or not self.headers.get("Content-Type", "").startswith("application/json"):
            return self.reply(403, {"error": "관리자 화면을 새로고침한 뒤 다시 시도해 주세요."})
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self.reply(413, {"error": "한 번에 저장하기에는 파일이 너무 큽니다."})
        try:
            request = json.loads(self.rfile.read(length))
            writes = [(content_path(item["path"]), item) for item in request.get("files", [])]
            deletes = [content_path(path) for path in request.get("deletes", [])]
        except (ValueError, KeyError, TypeError):
            return self.reply(400, {"error": "요청을 읽을 수 없습니다."})
        if any(target is None for target, _ in writes) or any(target is None for target in deletes):
            return self.reply(400, {"error": "content 폴더 밖이나 허용되지 않은 파일은 저장할 수 없습니다."})
        for target, item in writes:
            data = b64decode(item["base64"]) if "base64" in item else item.get("text", "").encode("utf-8")
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + ".tmp")
            temporary.write_bytes(data)
            temporary.replace(target)
        for target in deletes:
            if target.is_file():
                target.unlink()
            folder = target.parent
            while folder != CONTENT.resolve() and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent
        print(f"[관리자] 저장: {request.get('message') or '변경'} (파일 {len(writes)}개, 삭제 {len(deletes)}개)", flush=True)
        return self.reply(200, {"ok": True, "version": state["version"]})


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request, client_address):
        """The browser often cancels image/video downloads; that is not an error worth printing."""
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def main():
    rebuild()
    threading.Thread(target=watch, daemon=True).start()
    handler = functools.partial(Handler, directory=str(PUBLIC))
    with Server(("127.0.0.1", PORT), handler) as server:
        print(f"[미리보기] 사이트: http://localhost:{PORT}/", flush=True)
        print(f"[미리보기] 관리자: http://localhost:{PORT}/admin/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
