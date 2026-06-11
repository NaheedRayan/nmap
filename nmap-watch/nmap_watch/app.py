import asyncio
import os
import time

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Footer, Header, Input, Label, RichLog, Select

from . import differ, notifier, scanner, storage


class NmapWatchApp(App):
    TITLE = "nmap-watch"

    CSS = """
    #toolbar {
        height: 3;
        padding: 0 1;
        background: $boost;
        border-bottom: solid $primary;
        align: left middle;
    }
    #toolbar Label {
        width: auto;
        padding: 0 1;
        color: $text-muted;
    }
    #target-input {
        width: 30;
    }
    #scan-btn {
        width: 10;
        margin-left: 1;
    }
    #main-panels {
        height: 1fr;
    }
    #hosts-panel {
        width: 1fr;
        border: panel $primary;
        padding: 0 1;
    }
    #changes-panel {
        width: 1fr;
        border: panel $warning;
        padding: 0 1;
    }
    RichLog {
        height: 1fr;
    }
    #scan-type-select {
        width: 18;
        margin-left: 1;
    }
    #status {
        height: 1;
        background: $panel;
        color: $text-muted;
        padding: 0 1;
    }
    """

    BINDINGS = [
        Binding("r", "rescan", "Rescan"),
        Binding("p", "toggle_pause", "Pause"),
        Binding("c", "clear_log", "Clear"),
        Binding("t", "focus_target", "Target"),
        Binding("s", "focus_scan_type", "ScanType"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self, target, interval, scan_type, state_file, webhook):
        super().__init__()
        self.target = target
        self.interval = interval
        self.scan_type = scan_type
        self.state_file = state_file
        self.webhook = webhook
        self.paused = False
        self.scanning = False
        self._next_scan = interval
        self._scan_started: float = 0.0

    def compose(self) -> ComposeResult:
        yield Header()
        yield Horizontal(
            Label("Target:"),
            Input(
                value=self.target,
                placeholder="IP / hostname / CIDR  e.g. 192.168.1.0/24",
                id="target-input",
            ),
            Button("Scan", id="scan-btn", variant="primary"),
            Select(
                [(t, t) for t in ("quick", "default", "stealth", "full")],
                value=self.scan_type,
                id="scan-type-select",
            ),
            id="toolbar",
        )
        yield Horizontal(
            Vertical(RichLog(id="hosts-log", markup=True), id="hosts-panel"),
            Vertical(RichLog(id="changes-log", markup=True), id="changes-panel"),
            id="main-panels",
        )
        yield Label(id="status")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#hosts-panel").border_title = "Hosts"
        self.query_one("#changes-panel").border_title = "Changes"
        self.set_interval(1, self._tick)
        if self.target:
            self._do_scan()
        else:
            self.query_one("#target-input", Input).focus()
            self._log_change("[dim]Enter a target above and press Enter or click Scan.[/]")

    # ── input handlers ────────────────────────────────────────────

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "target-input":
            self._switch_target(event.value.strip())

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "scan-type-select":
            self.scan_type = str(event.value)
            self._refresh_status()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "scan-btn":
            value = self.query_one("#target-input", Input).value.strip()
            self._switch_target(value)

    def _switch_target(self, new_target: str) -> None:
        if not new_target:
            return
        changed = new_target != self.target
        self.target = new_target
        if changed:
            # clear state so new target gets a fresh baseline
            if os.path.exists(self.state_file):
                os.remove(self.state_file)
            self.query_one("#hosts-log", RichLog).clear()
            self.query_one("#changes-log", RichLog).clear()
            self._log_change(f"[cyan]► target changed → {new_target}[/]")
        self._next_scan = self.interval
        self._do_scan()

    # ── tick / scan loop ──────────────────────────────────────────

    def _tick(self) -> None:
        if self.scanning:
            self._refresh_status()
            return
        if self.paused or not self.target:
            return
        self._next_scan = max(0, self._next_scan - 1)
        self._refresh_status()
        if self._next_scan == 0:
            self._next_scan = self.interval
            self._do_scan()

    def _refresh_status(self) -> None:
        paused_tag = "  [bold red]PAUSED[/]" if self.paused else ""
        if not self.target:
            next_tag = "  [dim]no target[/]"
        elif self.scanning:
            elapsed = int(time.monotonic() - self._scan_started)
            next_tag = f"  [yellow]scanning {elapsed}s[/]"
        else:
            next_tag = f"  next: {self._next_scan}s"
        self.query_one("#status", Label).update(
            f"target=[cyan]{self.target or '—'}[/]  type=[green]{self.scan_type}[/]"
            f"{paused_tag}{next_tag}"
            "    [dim][t]target  [r]rescan  [p]pause  [c]clear  [q]quit[/]"
        )

    @work(exclusive=True, exit_on_error=False)
    async def _do_scan(self) -> None:
        if not self.target:
            return
        self.scanning = True
        self._scan_started = time.monotonic()
        self._refresh_status()
        try:
            current = await asyncio.to_thread(scanner.scan, self.target, self.scan_type)

            previous = storage.load(self.state_file)
            self._update_hosts(current)

            if previous is None:
                ts = current["timestamp"][11:19]
                n = len(current["hosts"])
                self._log_change(f"[cyan]■ baseline[/]  [dim]{ts}[/]  {n} host(s) up")
            else:
                d = differ.diff(previous, current)
                if not differ.is_empty(d):
                    self._render_diff(d, current)
                    msg = _build_msg(d)
                    await asyncio.to_thread(
                        notifier.notify,
                        "nmap-watch",
                        f"{self.target}: {msg}",
                        self.webhook,
                        {**d, "target": self.target, "timestamp": current["timestamp"]},
                    )

            storage.save(current, self.state_file)
        except Exception as e:
            self._log_change(f"[red]scan error:[/] {e}")
        finally:
            self.scanning = False
            self._next_scan = self.interval
            self._refresh_status()

    # ── display helpers ───────────────────────────────────────────

    def _update_hosts(self, scan: dict) -> None:
        log = self.query_one("#hosts-log", RichLog)
        log.clear()
        hosts = scan.get("hosts", {})
        if not hosts:
            log.write("[dim]no hosts up[/]")
            return
        for ip, data in sorted(hosts.items()):
            hostname = data.get("hostname", ip)
            label = ip if hostname == ip else f"{ip} [dim]({hostname})[/dim]"
            log.write(f"[bold green]●[/] {label}")
            ports = data.get("ports", {})
            for port, info in sorted(ports.items(), key=lambda x: int(x[0].split("/")[0])):
                svc = info.get("service", "")
                ver = info.get("version", "")
                log.write(f"  [cyan]{port:<14}[/] {svc:<14} [dim]{ver}[/]")
            if not ports:
                log.write("  [dim](no open ports)[/]")
            log.write("")

    def _render_diff(self, d: dict, scan: dict) -> None:
        ts = scan["timestamp"][11:19]

        for ip in d.get("new_hosts", []):
            self._log_change(f"[bold green][+] NEW HOST[/]  [cyan]{ip}[/]  [dim]{ts}[/]")
            self.notify(f"{ip} is up", title="New Host", severity="warning", timeout=8)

        for ip in d.get("down_hosts", []):
            self._log_change(f"[bold red][-] HOST DOWN[/]  [cyan]{ip}[/]  [dim]{ts}[/]")
            self.notify(f"{ip} went down", title="Host Down", severity="error", timeout=8)

        for ip, changes in d.get("changed_hosts", {}).items():
            opened = list(changes.get("opened", {}).keys())
            closed = list(changes.get("closed", {}).keys())
            parts = []
            if opened:
                parts.append(f"+{len(opened)} port(s)")
            if closed:
                parts.append(f"-{len(closed)} port(s)")
            if parts:
                self.notify(f"{ip}: {', '.join(parts)}", title="Port Change", severity="information", timeout=6)
            for port, info in changes.get("opened", {}).items():
                svc = info.get("service", "")
                self._log_change(
                    f"[green][+][/] [cyan]{ip}[/]  {port:<14} [green]{svc}[/]  [dim]{ts}[/]"
                )
            for port, info in changes.get("closed", {}).items():
                svc = info.get("service", "")
                self._log_change(
                    f"[red][-][/] [cyan]{ip}[/]  {port:<14} [red]{svc}[/]  [dim]{ts}[/]"
                )
            for port, versions in changes.get("changed", {}).items():
                self._log_change(
                    f"[yellow][~][/] [cyan]{ip}[/]  {port:<14} "
                    f"[dim]{versions['old']}[/] → [yellow]{versions['new']}[/]  [dim]{ts}[/]"
                )

    def _log_change(self, msg: str) -> None:
        self.query_one("#changes-log", RichLog).write(msg)

    # ── actions ───────────────────────────────────────────────────

    def action_rescan(self) -> None:
        if self.target:
            self._next_scan = self.interval
            self._do_scan()

    def action_toggle_pause(self) -> None:
        self.paused = not self.paused
        self._refresh_status()

    def action_clear_log(self) -> None:
        self.query_one("#changes-log", RichLog).clear()

    def action_focus_target(self) -> None:
        self.query_one("#target-input", Input).focus()

    def action_focus_scan_type(self) -> None:
        self.query_one("#scan-type-select", Select).focus()


def _build_msg(d: dict) -> str:
    parts = []
    if d.get("new_hosts"):
        parts.append(f"{len(d['new_hosts'])} new host(s)")
    if d.get("down_hosts"):
        parts.append(f"{len(d['down_hosts'])} host(s) down")
    for ip, changes in d.get("changed_hosts", {}).items():
        o = len(changes.get("opened", {}))
        c = len(changes.get("closed", {}))
        if o:
            parts.append(f"{ip}: {o} port(s) opened")
        if c:
            parts.append(f"{ip}: {c} port(s) closed")
    return ", ".join(parts) or "network changed"
