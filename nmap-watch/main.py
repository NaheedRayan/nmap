#!/usr/bin/env python3
import argparse
import sys

from nmap_watch.app import NmapWatchApp


def parse_interval(s: str) -> int:
    s = s.strip().lower()
    if s.endswith("h"):
        return int(s[:-1]) * 3600
    if s.endswith("m"):
        return int(s[:-1]) * 60
    if s.endswith("s"):
        return int(s[:-1])
    return int(s)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="nmap-watch",
        description="Monitor a host/subnet for port and host changes.",
    )
    parser.add_argument("target", nargs="?", default="127.0.0.1", help="IP, hostname, or CIDR range (e.g. 192.168.1.0/24)")
    parser.add_argument("--interval", default="5m", help="Scan interval (30s, 5m, 1h). Default: 5m")
    parser.add_argument(
        "--scan-type",
        choices=["quick", "default", "stealth", "full"],
        default="default",
        help="Scan type. stealth requires root. Default: default",
    )
    parser.add_argument("--state-file", default=".nmap-watch-state.json")
    parser.add_argument("--webhook", default=None, help="HTTP webhook URL for change alerts")
    args = parser.parse_args()

    try:
        interval = parse_interval(args.interval)
    except ValueError:
        print(f"Invalid interval: {args.interval!r}. Use 30s, 5m, 1h.")
        sys.exit(1)

    app = NmapWatchApp(
        target=args.target,
        interval=interval,
        scan_type=args.scan_type,
        state_file=args.state_file,
        webhook=args.webhook,
    )
    app.run()


if __name__ == "__main__":
    main()
