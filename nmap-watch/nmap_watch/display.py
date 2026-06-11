from rich.console import Console
from rich.table import Table
from rich import box
from rich.text import Text

console = Console()


def show_baseline(scan: dict, target: str) -> None:
    hosts = scan.get("hosts", {})
    ts = scan.get("timestamp", "")
    console.rule(f"[bold cyan]nmap-watch[/] baseline  {target}  {ts[:19]}")

    if not hosts:
        console.print("[yellow]No hosts up[/]")
        return

    for ip, data in sorted(hosts.items()):
        hostname = data.get("hostname", ip)
        label = f"{ip}" if hostname == ip else f"{ip} ({hostname})"
        console.print(f"\n[bold green]HOST UP[/]  {label}")
        _port_table(data.get("ports", {}))


def show_diff(d: dict, scan: dict, target: str) -> None:
    ts = scan.get("timestamp", "")
    console.rule(f"[bold cyan]nmap-watch[/] diff  {target}  {ts[:19]}")
    hosts = scan.get("hosts", {})

    for ip in d.get("new_hosts", []):
        data = hosts.get(ip, {})
        hostname = data.get("hostname", ip)
        label = f"{ip}" if hostname == ip else f"{ip} ({hostname})"
        console.print(f"[bold green][+] NEW HOST[/]  {label}")
        _port_table(data.get("ports", {}))

    for ip in d.get("down_hosts", []):
        console.print(f"[bold red][-] HOST DOWN[/]  {ip}")

    for ip, changes in d.get("changed_hosts", {}).items():
        data = hosts.get(ip, {})
        hostname = data.get("hostname", ip)
        label = f"{ip}" if hostname == ip else f"{ip} ({hostname})"
        console.print(f"\n[bold yellow][~] CHANGED[/]  {label}")

        for port, info in changes.get("opened", {}).items():
            svc = info.get("service", "")
            ver = info.get("version", "")
            console.print(f"  [green][+][/] {port:12}  {svc:12}  {ver}")

        for port, info in changes.get("closed", {}).items():
            svc = info.get("service", "")
            console.print(f"  [red][-][/] {port:12}  {svc}")

        for port, versions in changes.get("changed", {}).items():
            console.print(
                f"  [yellow][~][/] {port:12}  "
                f"[dim]{versions['old']}[/] → {versions['new']}"
            )


def show_no_changes() -> None:
    console.print("[dim]  no changes[/]")


def _port_table(ports: dict) -> None:
    if not ports:
        console.print("  [dim](no open ports detected)[/]")
        return
    t = Table(box=box.SIMPLE, show_header=True, header_style="bold")
    t.add_column("PORT", style="cyan", width=14)
    t.add_column("SERVICE", width=14)
    t.add_column("VERSION")
    for port, info in sorted(ports.items(), key=lambda x: int(x[0].split("/")[0])):
        t.add_row(port, info.get("service", ""), info.get("version", ""))
    console.print(t)
