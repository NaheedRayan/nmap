# Lab Report: nmap-watch — Real-Time Network Monitoring Tool
### Lab Module 2
**Course:** Network Security  
**Supervisor:** Prof. Dr. Md. Zulfiker Mahmud  
**Student:** NaheedRayan  
**Date:** June 12, 2026

---

## 1. Objective

This report presents **nmap-watch**, a tool built on top of Nmap that automates continuous network monitoring and surfaces changes in real time through a live terminal interface. The motivation behind this work is that one-shot manual scanning, while educational, is insufficient for practical network security — a network's state changes constantly, and detecting those changes quickly matters.

---

## 2. Problem Statement

Running `nmap` manually gives a snapshot of a network at a single point in time. This approach has three limitations:

1. **No baseline** — without a previous scan to compare against, there is no way to know what changed
2. **No alerting** — the operator must be watching the terminal at the exact moment a scan runs
3. **No continuity** — closing the terminal loses all scan history

`nmap-watch` solves all three.

---

## 3. Tool Overview

`nmap-watch` wraps Nmap's XML output format, runs scans on a configurable schedule, diffs each result against the last, and presents everything in a split-panel terminal UI with real-time change logging and desktop/webhook notifications.

### Screenshot

![nmap-watch running against localhost](ss.png)

The screenshot shows `nmap-watch` scanning `localhost` in `full` mode. Left panel: all live hosts with their open ports. Right panel: change log — a baseline was established (1 host, 18:22:50), followed by a sequence of port-state changes detected and logged with timestamps as ports opened and closed on `127.0.0.1`.

---

## 4. Architecture

```
nmap-watch/
└── nmap_watch/
    ├── scanner.py    — runs nmap -oX, parses XML → structured dict
    ├── differ.py     — diffs two snapshots → new/down hosts, port changes
    ├── storage.py    — persists scan state to JSON between runs
    ├── notifier.py   — desktop alerts (macOS/Linux) + HTTP webhook
    └── app.py        — Textual TUI: layout, tick loop, async scan worker
```

### Data Flow

```
Every N seconds:
  scanner.scan(target)
      └─ nmap -oX - -Pn [flags] [target]
             └─ parse XML → {timestamp, hosts: {ip: {ports, hostname}}}
                    │
                    ├─ differ.diff(previous, current)
                    │       └─ {new_hosts, down_hosts, changed_hosts}
                    │
                    ├─ storage.save(current)     ← update baseline
                    │
                    └─ notifier.notify()          ← if diff not empty
```

### Key Design Decisions

**`-oX -` (XML to stdout):** Nmap's normal text output is not reliably parseable. XML gives a stable, structured format — service names, versions, port states, hostnames are all proper fields, not string fragments.

**`-Pn` always on:** Hosts behind firewalls or external hosts typically block ICMP ping. Without `-Pn`, Nmap skips them entirely and silently reports no results. This flag forces Nmap to attempt port scanning regardless of host-discovery response.

**Async scan worker:** The Textual event loop runs on the main thread. Nmap scans can take seconds to minutes. The scan runs in `asyncio.to_thread` so the UI stays responsive — status bar updates, keyboard shortcuts, and the countdown timer all work while a scan is in progress.

**State file:** Scan results are persisted to `.nmap-watch-state.json` after every scan. This means the baseline survives a restart — the tool does not lose its reference point if restarted.

---

## 5. Scan Modes

| Mode | Nmap Flags | Trade-off |
|---|---|---|
| `quick` | `-F` | Top 100 ports — fast, misses uncommon ports |
| `default` | _(none)_ | Top 1000 ports — good general coverage |
| `stealth` | `-sS` | SYN scan, requires root — less likely to trigger IDS/logs |
| `full` | `-p-` | All 65535 ports — complete picture, slowest |

---

## 6. Change Detection

The differ compares two scan results and returns a structured object:

```python
{
  "new_hosts":  ["10.0.0.15"],
  "down_hosts": ["10.0.0.8"],
  "changed_hosts": {
    "10.0.0.5": {
      "opened":  {"8080/tcp": {"service": "http-alt", "version": ""}},
      "closed":  {"3306/tcp": {"service": "mysql",    "version": ""}},
      "changed": {"22/tcp":   {"old": "OpenSSH 7.4",  "new": "OpenSSH 8.9"}}
    }
  }
}
```

Any non-empty diff triggers:
- An in-app notification banner
- An entry in the changes log panel
- A desktop OS notification (macOS via `osascript`, Linux via `notify-send`)
- An HTTP POST to a configured webhook URL with the full diff payload

---

## 7. Use Cases

### 7.1 Home Network Security Monitoring

**Scenario:** A home user wants to know if any unexpected device joins their WiFi or opens a new port (e.g., a smart TV or IoT device starts serving an admin interface).

**How nmap-watch helps:** Run it against the home subnet (`192.168.1.0/24`) on a 5-minute interval. Any new device appearing triggers an immediate desktop notification. No manual scanning required.

```bash
python main.py 192.168.1.0/24 --interval 5m --scan-type quick
```

---

### 7.2 Server Hardening Verification

**Scenario:** A sysadmin deploys a new server and wants to verify that only the intended ports are exposed — and that no unexpected service accidentally opens a port later (e.g., a misconfigured daemon or a cron job).

**How nmap-watch helps:** Establish a baseline immediately after deployment. Any port that opens after the baseline triggers an alert. The state file acts as a contract — "these are the ports that should be open."

```bash
python main.py 203.0.113.45 --interval 1m --scan-type default
```

---

### 7.3 Penetration Testing — Continuous Reconnaissance

**Scenario:** During a time-boxed penetration test, a tester wants to monitor a target for services that appear only during business hours or change state as the target undergoes maintenance.

**How nmap-watch helps:** Run in the background throughout the engagement. The change log provides a timestamped record of every port-state transition observed. The full scan mode ensures no ports are missed.

```bash
sudo python main.py 10.10.10.0/24 --interval 2m --scan-type stealth
```

---

### 7.4 DevOps / CI Pipeline Validation

**Scenario:** After a deployment, a team wants to confirm that services came up on the correct ports and nothing unexpected is exposed — as an automated post-deploy check.

**How nmap-watch helps:** Run a single scan pass, compare against a known-good baseline stored in the state file, and fail the pipeline if the diff is non-empty. The webhook integration allows sending results to Slack, PagerDuty, or any CI system.

```bash
python main.py staging.example.com --webhook https://hooks.slack.com/... --interval 60s
```

---

### 7.5 Network Incident Response

**Scenario:** A security team receives an alert that a host may be compromised. They need to watch it in real time to observe whether it opens new listening ports (indicative of a backdoor or C2 implant).

**How nmap-watch helps:** Point it at the suspect host with a short interval. The change log captures exactly when a new port opens, which can be correlated with other log sources (firewall logs, process lists) for forensic reconstruction of the incident timeline.

```bash
sudo python main.py 10.0.0.42 --interval 15s --scan-type full
```

---

### 7.6 IoT / Embedded Device Auditing

**Scenario:** An organization deploys a batch of IoT sensors on an isolated VLAN. Over time, firmware updates may enable new services. The team needs to detect any service surface expansion.

**How nmap-watch helps:** Monitor the IoT VLAN continuously. Any new service appearing on any device — even across hundreds of IPs — shows up in the change log with the exact IP, port, and service name. The webhook integration pushes alerts to whatever monitoring system the team already uses.

```bash
python main.py 172.16.50.0/24 --interval 10m --scan-type default --webhook https://ops.example.com/alerts
```

---

## 8. Limitations

- **Scan speed vs. accuracy trade-off:** On large subnets, the time between scans grows. A short-lived port (open for < 1 scan interval) will not be detected.
- **Stealth scan requires root:** On systems where running as root is restricted, stealth mode is unavailable and the TCP connect scan may appear in application logs on the target.
- **No historical search:** The changes panel is an in-memory log — it does not persist across restarts. Long-term history would require piping the change events to a log file or database.

---

## 9. Conclusion

`nmap-watch` translates Nmap from a point-in-time diagnostic tool into a continuous monitoring system. By combining scheduled scanning, structured diffing, persistent state, and real-time alerting, it addresses practical needs across home users, sysadmins, DevOps engineers, and security teams. The tool demonstrates that even a well-established utility like Nmap gains significant operational value when wrapped in automation and change detection.

---

## References

- Nmap Official Documentation: https://nmap.org/docs.html
- Lab Module 2 — Prof. Dr. Md. Zulfiker Mahmud
- Textual TUI Framework: https://textual.textualize.io/
