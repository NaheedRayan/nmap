import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

SCAN_FLAGS = {
    "quick":   ["-F"],
    "default": [],
    "stealth": ["-sS"],
    "full":    ["-p-"],
}

# -Pn: skip host-discovery ping so firewalled/external hosts aren't skipped
BASE_FLAGS = ["-Pn"]


def scan(target: str, scan_type: str = "default") -> dict:
    flags = SCAN_FLAGS.get(scan_type, [])
    cmd = ["nmap", "-oX", "-"] + BASE_FLAGS + flags + [target]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"nmap failed: {result.stderr.strip()}")
    return _parse_xml(result.stdout)


def _parse_xml(xml_str: str) -> dict:
    root = ET.fromstring(xml_str)
    hosts = {}
    for host in root.findall("host"):
        state_el = host.find("status")
        if state_el is None or state_el.get("state") != "up":
            continue

        addr_el = host.find("address[@addrtype='ipv4']")
        if addr_el is None:
            continue
        ip = addr_el.get("addr")

        hostname = ip
        hostname_el = host.find("hostnames/hostname")
        if hostname_el is not None:
            hostname = hostname_el.get("name", ip)

        ports = {}
        for port in host.findall("ports/port"):
            port_state = port.find("state")
            if port_state is None or port_state.get("state") != "open":
                continue
            proto = port.get("protocol", "tcp")
            portid = port.get("portid")
            key = f"{portid}/{proto}"

            service_el = port.find("service")
            service = ""
            version = ""
            if service_el is not None:
                service = service_el.get("name", "")
                parts = [
                    service_el.get("product", ""),
                    service_el.get("version", ""),
                    service_el.get("extrainfo", ""),
                ]
                version = " ".join(p for p in parts if p).strip()

            ports[key] = {"state": "open", "service": service, "version": version}

        hosts[ip] = {
            "state": "up",
            "hostname": hostname,
            "ports": ports,
        }

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "hosts": hosts,
    }
