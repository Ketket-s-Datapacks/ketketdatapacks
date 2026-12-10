"""Loopback HTTP transport for Studio. No filesystem paths are accepted over HTTP."""
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import json
from pathlib import Path
import re
import secrets
import socket
from threading import Lock, Thread
from time import monotonic

from release_source import Registry, ReleaseError
from deploy_store import safe
from release_zip import file_lock, write_atomic
from studio.inventory import Inventory, image
from studio.operations import ApiError, Cli, Jobs
from studio.commands import operation


STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/studio.css": ("studio.css", "text/css; charset=utf-8"),
          "/studio.js": ("studio.js", "text/javascript; charset=utf-8"),
          "/managers.js": ("managers.js", "text/javascript; charset=utf-8")}
JOB = re.compile(r"/api/jobs/([a-f0-9]{32})")
ICON = re.compile(r"/icons/([a-z0-9-]{1,100})\.png")
MANAGER = re.compile(r"/api/managers/(git|deploy|release|new)")
REFS = re.compile(r"/api/refs/([a-z0-9][a-z0-9-]{0,59})")
TOKEN = re.compile(r"[a-f0-9]{32}")


class Studio(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, portal, port, *, cli=None, announce=print):
        super().__init__(("127.0.0.1", port), Handler)
        self.portal = portal
        self.host_header = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host_header}"
        self.ticket = secrets.token_urlsafe(32)
        self.ticket_expiry = monotonic() + 300
        self.control_secret = secrets.token_hex(32)
        self.stopping = False
        self.session = self.csrf = None
        self.expires = 0
        self.auth_lock = Lock()
        self.cli = cli if cli is not None else Cli(portal)
        self.jobs = Jobs(self.cli, announce)
        self.inventory = Inventory(portal, self.cli, self.jobs)
        self.jobs.changed = self.inventory.invalidate

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def server_close(self):
        super().server_close()
        if hasattr(self, "jobs"):
            self.jobs.pool.shutdown(wait=False, cancel_futures=True)

    @property
    def launch_url(self):
        return f"{self.origin}/#launch={self.ticket}"

    def renew(self):
        with self.auth_lock:
            self.ticket = secrets.token_urlsafe(32)
            self.ticket_expiry = monotonic() + 300
            return self.launch_url

    def authenticate(self, request, data=None):
        with self.auth_lock:
            if data is not None:
                supplied = data.get("launch")
                if (set(data) != {"launch"} or not self.ticket or not isinstance(supplied, str)
                        or monotonic() >= self.ticket_expiry
                        or not supplied.isascii() or not hmac.compare_digest(supplied, self.ticket)):
                    raise ApiError(403, "invalid_launch", "Open the one-time Studio link printed by the local CLI.")
                # Reopening the same browser preserves its queued jobs and approval context.
                if request.cookie() != self.session or self.session is None or monotonic() >= self.expires:
                    self.session, self.csrf = secrets.token_hex(32), secrets.token_hex(32)
                self.expires = monotonic() + 43200
                self.ticket = None
                return self.session
            session = request.cookie()
            if not session or not self.session or monotonic() >= self.expires or not hmac.compare_digest(session, self.session):
                raise ApiError(401, "session_required", "Open the Studio link from the local CLI.")
            if request.command == "POST":
                csrf = request.headers.get("X-Studio-CSRF", "")
                if not csrf.isascii() or not hmac.compare_digest(csrf, self.csrf):
                    raise ApiError(403, "csrf_rejected", "Reload Studio and retry the request.")
            return session


class Handler(BaseHTTPRequestHandler):
    server_version = "KetketStudio"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *_):
        # No URLs, session headers, bodies, or CLI output in HTTP logs.
        return

    def do_GET(self):
        self.handle_route()

    def do_POST(self):
        self.handle_route()

    def handle_route(self):
        try:
            path = self.path
            if path in ("/local/launcher/session", "/local/launcher/stop"):
                self.local_control(path)
                return
            self.validate_headers()
            if self.command == "GET" and path in STATIC:
                name, mime = STATIC[path]
                self.response(200, (Path(__file__).parent / "static" / name).read_bytes(), mime)
                return
            if self.command == "POST" and path == "/api/session":
                owner = self.server.authenticate(self, self.body())
                self.json(200, {"csrf": self.server.csrf},
                          cookie=f"ketket_studio={owner}; HttpOnly; SameSite=Strict; Path=/")
                return
            owner = self.server.authenticate(self)
            self.route(path, owner)
        except ApiError as exc:
            self.json(exc.status, {"error": {"code": exc.code, "message": str(exc)}})
        except (ReleaseError, OSError):
            self.json(503, {"error": {"code": "local_data_unavailable", "message": "Local workspace data could not be read."}})

    def local_control(self, path):
        studio = self.server
        credentials = self.headers.get_all("X-Ketket-Control", [])
        if (self.command != "POST" or self.headers.get_all("Host") != [studio.host_header]
                or self.headers.get("Origin") is not None or self.headers.get("Sec-Fetch-Site") is not None
                or len(credentials) != 1 or not credentials[0].isascii()
                or not hmac.compare_digest(studio.control_secret, credentials[0])):
            raise ApiError(403, "launcher_control_rejected", "Launch control requires local launcher authentication.")
        if path.endswith("/session"):
            if studio.stopping:
                raise ApiError(409, "studio_stopping", "Wait for Studio to stop before reopening it.")
            self.json(200, {"url": studio.renew()})
            return
        with studio.jobs.lock:
            if any(job["state"] in ("queued", "running") for job in studio.jobs.items.values()):
                raise ApiError(409, "studio_busy", "Wait for the running jobs before closing Studio.")
            studio.stopping = True
            studio.jobs.stopping = True
        self.json(200, {"status": "stopping"})
        Thread(target=studio.shutdown, daemon=True).start()

    def validate_headers(self):
        if self.headers.get_all("Host") != [self.server.host_header]:
            raise ApiError(403, "host_rejected", "Use the exact loopback URL printed by Studio.")
        origins = self.headers.get_all("Origin", [])
        if ((self.command == "POST" or origins) and origins != [self.server.origin]
                or self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")):
            raise ApiError(403, "origin_rejected", "Use the same Studio browser origin.")

    def cookie(self):
        try:
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        value = cookies.get("ketket_studio")
        return value.value if value and re.fullmatch(r"[a-f0-9]{64}", value.value) else None

    def body(self):
        sizes = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") or len(sizes) != 1 or not re.fullmatch(r"[0-9]{1,5}", sizes[0])
                or not 1 <= int(sizes[0]) <= 16384 or self.headers.get_content_type() != "application/json"):
            raise ApiError(400, "invalid_body", "Send a JSON object with at most 16384 bytes.")
        try:
            data = json.loads(self.rfile.read(int(sizes[0])))
        except (ValueError, OSError):
            data = None
        if not isinstance(data, dict):
            raise ApiError(400, "invalid_json", "Send a JSON object.")
        return data

    def route(self, path, owner):
        studio = self.server
        if self.command == "GET":
            if path == "/api/session":
                self.json(200, {"csrf": studio.csrf})
                return
            if path == "/api/dashboard":
                self.json(200, studio.cli.public(studio.inventory.dashboard()))
                return
            if path == "/api/projects":
                self.json(200, studio.cli.public({"projects": studio.inventory.snapshot()["projects"]}))
                return
            if match := MANAGER.fullmatch(path):
                self.json(200, studio.cli.public(studio.inventory.manager(match[1])))
                return
            if match := REFS.fullmatch(path):
                self.json(200, studio.cli.public(studio.inventory.refs(match[1])))
                return
            if path == "/api/activity":
                self.json(200, {"jobs": studio.jobs.activity(owner)})
                return
            if path == "/api/settings":
                data = studio.cli.run(("connections",))
                settings = data.get("result", {}).get("services", {})
                info = studio.inventory.snapshot()
                self.json(200, studio.cli.public({"workspace": str(studio.portal.parent),
                          "server": info.get("deployment"), "world": info["deploy_detail"].get("world"),
                          "services": settings, "checks": studio.jobs.connections}))
                return
            if path == "/brand.png":
                asset = image(studio.portal / ".media/datapack-other/icon.png")
                if asset:
                    self.response(200, asset, "image/png")
                    return
            if match := ICON.fullmatch(path):
                asset = studio.inventory.icon(match[1])
                if asset:
                    self.response(200, asset, "image/png")
                    return
            if match := JOB.fullmatch(path):
                self.json(200, studio.jobs.get(owner, match[1]))
                return
        elif path == "/api/jobs":
            data = self.body()
            if set(data) != {"operation", "parameters"}:
                raise ApiError(400, "invalid_request", "Select an operation and parameters.")
            command = operation(Registry(studio.portal), data["operation"], data["parameters"])
            self.json(202, studio.jobs.start(owner, data["operation"], command))
            return
        elif path == "/api/confirm":
            data = self.body()
            if (set(data) != {"review", "code"} or not isinstance(data["review"], str)
                    or not TOKEN.fullmatch(data["review"]) or not isinstance(data["code"], str)
                    or not re.fullmatch(r"[ A-Z-]{0,32}", data["code"])):
                raise ApiError(400, "invalid_confirmation", "Confirm the reviewed scope in Studio.")
            self.json(202, studio.jobs.confirm(owner, data["review"], data["code"]))
            return
        raise ApiError(404, "route_not_found", "This Studio endpoint does not exist.")

    def json(self, code, data, *, cookie=None):
        self.response(code, json.dumps(data, ensure_ascii=True).encode(), "application/json; charset=utf-8", cookie=cookie)

    def response(self, code, content, mime, *, cookie=None):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
                         "connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(content)


def serve(portal, port, *, quiet=False):
    if not 0 <= port <= 65535:
        raise ReleaseError("studio_invalid_port", "Use a port between 0 and 65535. Port 0 selects a free local port.")
    folder = safe(portal / ".local")
    folder.mkdir(exist_ok=True)
    state = safe(folder / "studio-instance.json")
    try:
        with file_lock(safe(folder / "studio-instance.lock"), "studio_already_running"), Studio(portal, port) as studio:
            write_atomic(state, json.dumps({"port": studio.server_port, "control": studio.control_secret}).encode())
            try:
                if not quiet:
                    print(f"Open this one-time local link in your browser:\n{studio.launch_url}", flush=True)
                studio.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                state.unlink(missing_ok=True)
    except OSError:
        raise ReleaseError("studio_bind_failed", "Studio could not bind to that loopback port. Try --port 0.") from None
