"""Preview the site on this PC and edit it with the admin page, without deploying.

    python -X utf8 tools/serve.py          # then open http://localhost:8000/

- Builds the site into public/ and serves it at http://localhost:8000/
- The admin page is at http://localhost:8000/admin/index.html
  Choose "로컬 저장소로 작업" (Work with Local Repository) and pick this project
  folder. Saving there changes the files in content/ on this PC only.
- Whenever a file in content/, admin/, assets/ or build.py changes, the site is
  rebuilt; reload the browser tab to see it. Nothing is pushed to GitHub.
"""
import functools
import http.server
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

WATCH = [ROOT / "content", ROOT / "admin", ROOT / "assets", ROOT / "sitegen", ROOT / "build.py"]
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000


def snapshot():
    state = {}
    for path in WATCH:
        files = [path] if path.is_file() else path.rglob("*")
        for file in files:
            if file.is_file() and ".sveltia-tmp" not in file.name:
                stat = file.stat()
                state[file] = (stat.st_mtime_ns, stat.st_size)
    return state


def rebuild():
    """Run build.py in a fresh process so changes to build.py and sitegen/ take effect too."""
    started = time.time()
    result = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "build.py")], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if result.returncode == 0:
        print(f"[미리보기] 다시 만들었습니다 ({time.time() - started:.0f}초). 브라우저를 새로고침하세요.", flush=True)
    else:  # show the reason and keep serving the last good build
        reason = (result.stderr.strip().splitlines() or ["알 수 없는 오류"])[-1]
        print(f"[미리보기] 빌드 실패: {reason}", flush=True)


def watch():
    last = snapshot()
    while True:
        time.sleep(1.5)
        current = snapshot()
        if current != last:
            time.sleep(1.0)  # let the editor finish writing every file of the save
            last = snapshot()
            rebuild()


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".yml": "text/yaml", ".webp": "image/webp"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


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
    handler = functools.partial(Handler, directory=str(ROOT / "public"))
    with Server(("127.0.0.1", PORT), handler) as server:
        print(f"[미리보기] 사이트: http://localhost:{PORT}/", flush=True)
        print(f"[미리보기] 관리자: http://localhost:{PORT}/admin/index.html", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
