"""Open or stop the portal's single loopback Studio instance."""
import argparse
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from time import monotonic, sleep
import webbrowser

from deploy_store import safe
from release_source import ReleaseError
from release_zip import file_lock, write_atomic


PORTAL = Path(__file__).resolve().parents[2]
children = {}


def control(state, action):
    try:
        info = json.loads(safe(state).read_bytes())
        port, secret = info["port"], info["control"]
        if type(port) is not int or not 1 <= port <= 65535 or not re.fullmatch(r"[a-f0-9]{64}", secret):
            raise ValueError
    except FileNotFoundError:
        return None
    except (ValueError, TypeError, KeyError):
        raise ReleaseError("studio_state_invalid", "The local Studio state is malformed. Check the portal .local folder.") from None
    session = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        session.request("POST", f"/local/launcher/{action}", b"", {"X-Ketket-Control": secret})
        response = session.getresponse()
        data = json.loads(response.read(8192))
        if response.status != 200:
            raise ReleaseError("studio_control_refused", data.get("error", {}).get("message", "Studio declined the request."))
        if action == "session" and not re.fullmatch(rf"http://127\.0\.0\.1:{port}/#launch=[A-Za-z0-9_-]{{43}}", data.get("url", "")):
            raise ReleaseError("studio_control_invalid", "The local Studio link could not be validated.")
        return data
    except (ConnectionRefusedError, ConnectionResetError):
        return None
    except (TimeoutError, HTTPException, ValueError):
        raise ReleaseError("studio_control_unavailable", "The Studio port is busy or did not answer the trusted launcher.") from None
    finally:
        session.close()


def launch(portal, action):
    folder = safe(portal / ".local")
    folder.mkdir(exist_ok=True)
    state = safe(folder / "studio-instance.json")
    with file_lock(safe(folder / "studio-launcher.lock"), "studio_launcher_busy"):
        current = control(state, action)
        if action == "stop":
            deadline = monotonic() + 8
            while current and monotonic() < deadline:
                try:
                    with file_lock(safe(folder / "studio-instance.lock"), "studio_stopping"):
                        break
                except ReleaseError as exc:
                    if exc.code != "studio_stopping":
                        raise
                    sleep(0.1)
            else:
                if current:
                    raise ReleaseError("studio_stop_unconfirmed", "Studio has not confirmed shutdown.")
            if child := children.pop(portal, None):
                child.wait(timeout=5)
            return current
        if current:
            return current
        trace = safe(folder / "studio-launch.log")
        with trace.open("wb") as log:
            child = subprocess.Popen([sys.executable, "-B", str(portal / "tools/ketket.py"), "studio", "--port", "0",
                                      "--quiet-launch"], cwd=portal, stdin=subprocess.DEVNULL,
                                     stdout=log, stderr=subprocess.STDOUT,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        children[portal] = child
        deadline = monotonic() + 12
        while monotonic() < deadline:
            if result := control(state, "session"):
                return result
            if child.poll() is not None:
                break
            sleep(0.15)
        raise ReleaseError("studio_launch_failed", "Studio did not become ready. Check .local/studio-launch.log.")


def shortcut(portal):
    source = (portal / ".media/datapack-other/icon.png").read_bytes()
    if not source.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ReleaseError("studio_icon_invalid", "The existing workspace icon is unreadable.")
    width, height = struct.unpack(">II", source[16:24])
    if not 1 <= width <= 256 or not 1 <= height <= 256:
        raise ReleaseError("studio_icon_invalid", "The workspace icon exceeds the Windows shortcut icon size.")
    icon = safe(portal / ".local" / "studio.ico")
    icon.parent.mkdir(exist_ok=True)
    directory = struct.pack("<HHHBBBBHHII", 0, 1, 1, width % 256, height % 256, 0, 0, 1, 32, len(source), 22)
    write_atomic(icon, directory + source)
    subprocess.run(["powershell.exe", "-NoProfile", "-File", str(portal / "tools/studio/shortcut.ps1"),
                    "-Portal", str(portal), "-Icon", str(icon)], check=True, cwd=portal)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("open", "stop", "shortcut"), default="open", nargs="?")
    args = parser.parse_args(argv)
    try:
        if args.action == "shortcut":
            shortcut(PORTAL)
            print("Development Center shortcut created.")
        else:
            result = launch(PORTAL, "session" if args.action == "open" else "stop")
            if args.action == "open" and not webbrowser.open(result["url"], new=2):
                print(result["url"])
            elif args.action == "stop":
                print("Studio is stopping." if result else "Studio is not running.")
        return 0
    except (ReleaseError, OSError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
