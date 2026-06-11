# nmap-watch

A real-time network monitoring tool that wraps [Nmap](https://nmap.org/) in a live terminal UI. It continuously scans a target host or subnet, displays the current state of all discovered hosts and open ports, and highlights changes between scans — new hosts, hosts that went down, and ports that opened or closed.

![nmap-watch screenshot](ss.png)

---

## Features

- **Live TUI** — split-panel interface built with [Textual](https://textual.textualize.io/): left panel shows current hosts/ports, right panel streams a change log
- **Continuous monitoring** — scans on a configurable interval (seconds, minutes, or hours)
- **Change detection** — diffs each scan against the previous baseline and surfaces new hosts, downed hosts, and port-level changes
- **Multiple scan modes** — `quick` (`-F`), `default`, `stealth` (`-sS`, requires root), `full` (`-p-`)
- **Desktop notifications** — OS-native alerts on macOS and Linux when changes are detected
- **Webhook alerts** — POSTs a JSON payload to any HTTP endpoint on change
- **Keyboard-driven** — full keyboard control without leaving the terminal

---

## Requirements

- Python 3.10+
- [Nmap](https://nmap.org/) installed and on your `$PATH`
- `pip` dependencies: `textual >= 0.80`, `rich >= 13.0`

Install Nmap:

```bash
# Debian / Ubuntu
sudo apt install nmap

# Fedora / RHEL
sudo yum install nmap

# macOS
brew install nmap
```

---

## Installation

```bash
git clone https://github.com/NaheedRayan/nmap-watch.git
cd nmap-watch/nmap-watch
pip install -r requirements.txt
```

---

## Usage

```bash
python main.py [target] [options]
```

### Arguments

| Argument | Default | Description |
|---|---|---|
| `target` | `127.0.0.1` | IP address, hostname, or CIDR range (e.g. `192.168.1.0/24`) |
| `--interval` | `5m` | Scan interval — accepts `30s`, `5m`, `1h` |
| `--scan-type` | `default` | One of: `quick`, `default`, `stealth`, `full` |
| `--state-file` | `.nmap-watch-state.json` | Path to persist scan state between runs |
| `--webhook` | — | HTTP URL to POST change alerts to |

### Examples

```bash
# Monitor localhost every 5 minutes
python main.py

# Monitor a subnet every 30 seconds
python main.py 192.168.1.0/24 --interval 30s

# Full port scan of a single host every hour
python main.py 10.0.0.1 --interval 1h --scan-type full

# With webhook alerting
python main.py 192.168.1.0/24 --webhook https://hooks.example.com/alerts
```

### Keyboard Shortcuts

| Key | Action |
|---|---|
| `r` | Trigger an immediate rescan |
| `p` | Pause / resume the scan loop |
| `c` | Clear the changes log |
| `t` | Focus the target input field |
| `s` | Focus the scan type selector |
| `q` | Quit |

---

## Architecture

```
nmap-watch/
└── nmap_watch/
    ├── scanner.py    # Runs nmap -oX, parses XML output into dicts
    ├── differ.py     # Diffs two scan snapshots → new/down hosts, port changes
    ├── storage.py    # Persists scan state to JSON between runs
    ├── notifier.py   # Desktop (osascript / notify-send) and webhook alerts
    ├── display.py    # Rich rendering helpers
    └── app.py        # Textual TUI — layout, event loop, scan worker
```

### Data flow

```
main.py → NmapWatchApp
            │
            ├─ every N seconds → scanner.scan(target)
            │       └─ nmap -oX - [flags] [target]
            │              └─ _parse_xml() → {timestamp, hosts: {ip: {ports, ...}}}
            │
            ├─ differ.diff(previous, current)
            │       └─ {new_hosts, down_hosts, changed_hosts}
            │
            ├─ storage.save(current)   ← persist baseline
            │
            └─ notifier.notify()       ← desktop + webhook if changes
```

---

## Scan Types

| Mode | Nmap Flags | Description |
|---|---|---|
| `quick` | `-F` | Top 100 ports only — fastest |
| `default` | _(none)_ | Top 1000 ports |
| `stealth` | `-sS` | SYN scan — requires root/sudo |
| `full` | `-p-` | All 65535 ports — slowest |

All modes pass `-Pn` to skip host-discovery ping, so firewalled or external hosts are not skipped.

---

## Webhook Payload

When a change is detected, a JSON payload is POSTed:

```json
{
  "title": "nmap-watch",
  "message": "192.168.1.5: 1 port(s) opened",
  "target": "192.168.1.0/24",
  "timestamp": "2026-06-12T10:30:00+00:00",
  "new_hosts": [],
  "down_hosts": [],
  "changed_hosts": {
    "192.168.1.5": {
      "opened": { "8080/tcp": { "state": "open", "service": "http", "version": "" } },
      "closed": {},
      "changed": {}
    }
  }
}
```

---

## License

MIT
