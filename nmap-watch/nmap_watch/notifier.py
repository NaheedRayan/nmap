import json
import subprocess
import sys
import urllib.request
import urllib.error


def notify(title: str, message: str, webhook_url: str | None = None, diff: dict | None = None) -> None:
    _desktop(title, message)
    if webhook_url:
        _webhook(webhook_url, title, message, diff)


def _desktop(title: str, message: str) -> None:
    try:
        if sys.platform == "darwin":
            script = (
                f'display notification "{_esc(message)}" '
                f'with title "{_esc(title)}" '
                f'subtitle "nmap-watch" '
                f'sound name "Funk"'
            )
            subprocess.run(["osascript", "-e", script], capture_output=True, timeout=5)
        elif sys.platform.startswith("linux"):
            subprocess.run(
                ["notify-send", "--urgency=normal", "--icon=network-wired", title, message],
                capture_output=True, timeout=5,
            )
    except Exception:
        pass


def _webhook(url: str, title: str, message: str, diff: dict | None) -> None:
    payload = {"title": title, "message": message}
    if diff:
        payload.update(diff)
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urllib.request.urlopen(req, timeout=5)
    except (urllib.error.URLError, OSError) as e:
        print(f"[webhook error] {e}")


def _esc(s: str) -> str:
    return s.replace('"', '\\"').replace("'", "\\'")
