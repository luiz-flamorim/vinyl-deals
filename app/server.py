"""Local web server. Only this computer can reach it.

Terminal messages are in Brazilian Portuguese, for the person using the app.
"""
import json
import mimetypes
import os
import re
import socket
import sys
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from .config import ROOT
from .orchestrator import Orchestrator

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("image/webp", ".webp")

ACTIONS = {
    "/api/follow": "follow", "/api/unfollow": "unfollow", "/api/remove-listing": "remove_listing",
    "/api/threshold": "set_threshold", "/api/artist": "set_artist", "/api/manual-price": "set_manual_price",
    "/api/read": "mark_read", "/api/update-now": "update_now", "/api/settings": "save_settings",
    "/api/check-version": "check_version", "/api/install-version": "install_version",
}

WELCOME = """
Oi, {name}! O {title} {version} está pronto.

  Ele vai abrir no seu navegador. Se não abrir, acesse: {address}

  Deixe esta janela aberta enquanto usa o app.
  Para fechar o app, é só fechar esta janela.
"""


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, body, kind="application/json"):
            if kind == "application/json":
                body = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", kind + ("" if kind.startswith("image/") else "; charset=utf-8"))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "max-age=31536000" if kind.startswith("image/") else "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def allowed(self):
            """Refuse other hostnames, and requests made by other websites open in the browser."""
            host, origin = self.headers.get("Host", ""), self.headers.get("Origin")
            local = re.fullmatch(r"(localhost|127\.0\.0\.1):\d+", host)
            same = origin in (None, "http://" + host) and self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none")
            page = urlsplit(self.path).path == "/"  # following a link to the app is fine
            return bool(local and (same or (page and self.command == "GET")))

        def do_GET(self):
            self.answer(self.get)

        def do_POST(self):
            self.answer(self.post)

        def answer(self, action):
            try:
                if not self.allowed():
                    return self.send(403, {"error": "Local use only"})
                action()
            except ValueError as error:
                self.send(400, {"error": str(error)})
            except BrokenPipeError:
                pass
            except Exception:
                print("\n{}, algo deu errado. Se continuar, envie as linhas abaixo para quem criou o app:".format(app.config["userName"]))
                traceback.print_exc()
                self.send(500, {"error": "Something went wrong. Details are in the terminal window."})

        def get(self):
            url = urlsplit(self.path)
            if url.path == "/api/state":
                return self.send(200, app.state())
            if url.path == "/api/search":
                return self.send(200, app.search(parse_qs(url.query).get("q", [""])[0]))
            path = unquote(url.path)
            if path == "/":
                file = ROOT / "web" / "index.html"
            elif re.fullmatch(r"/(css|js)/[\w-]+\.(css|js)", path):
                file = ROOT / "web" / path[1:]
            elif re.fullmatch(r"/covers/[0-9a-f]{32}\.(jpg|png|webp)", path):
                file = app.data_dir / path[1:]
            else:
                return self.send(404, {"error": "Not found"})
            if not file.is_file():
                return self.send(404, {"error": "Not found"})
            self.send(200, file.read_bytes(), mimetypes.guess_type(file.name)[0])

        def post(self):
            name = ACTIONS.get(urlsplit(self.path).path)
            if not name:
                return self.send(404, {"error": "Not found"})
            if not self.headers.get("Content-Type", "").startswith("application/json"):
                return self.send(415, {"error": "Send JSON"})
            size = int(self.headers.get("Content-Length", 0))
            if size > 10_000:
                raise ValueError("Request too large")
            body = json.loads(self.rfile.read(size) or b"{}")
            try:
                result = getattr(app, name)(**body)
            except TypeError:
                traceback.print_exc()
                raise ValueError("The request was incomplete.")
            self.send(200, {"state": app.state(), "result": result})

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True


def restart_soon(app):
    """Starts the new code in this same window, once the page has its answer."""
    def go():
        with app.db.lock:
            os.execv(sys.executable, [sys.executable, "-m", "app.server"])
    threading.Timer(1, go).start()


def main():
    if "--check" in sys.argv:  # the updater's trial run: load everything, then stop
        Orchestrator(sys.argv[sys.argv.index("--check") + 1]).state()
        return
    app = Orchestrator()
    app.restart = lambda: restart_soon(app)
    port, name, title = app.config["port"], app.config["userName"], app.config["appName"]
    address = "http://localhost:{}".format(port)
    with socket.socket() as probe:
        running = probe.connect_ex(("127.0.0.1", port)) == 0
    if running:
        print("{}, o {} já está aberto. Abrindo no navegador: {}".format(name, title, address))
        webbrowser.open(address)
        return
    server = Server(("127.0.0.1", port), make_handler(app))
    print(WELCOME.format(name=name, title=title, version=app.version, address=address), flush=True)
    threading.Thread(target=app.check_version_quietly, daemon=True).start()
    app.improve_covers_soon()
    if "--open" in sys.argv:
        threading.Timer(0.5, webbrowser.open, [address]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAté logo, {}! O {} foi fechado.".format(name, title))


if __name__ == "__main__":
    main()
