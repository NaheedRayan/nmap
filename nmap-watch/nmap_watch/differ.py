def diff(old: dict, new: dict) -> dict:
    old_hosts = old.get("hosts", {})
    new_hosts = new.get("hosts", {})

    old_ips = set(old_hosts)
    new_ips = set(new_hosts)

    new_host_list = sorted(new_ips - old_ips)
    down_host_list = sorted(old_ips - new_ips)

    changed_hosts = {}
    for ip in old_ips & new_ips:
        old_ports = old_hosts[ip].get("ports", {})
        new_ports = new_hosts[ip].get("ports", {})

        opened = {p: new_ports[p] for p in new_ports if p not in old_ports}
        closed = {p: old_ports[p] for p in old_ports if p not in new_ports}
        changed = {}
        for p in old_ports.keys() & new_ports.keys():
            old_v = old_ports[p].get("version", "")
            new_v = new_ports[p].get("version", "")
            if old_v != new_v and (old_v or new_v):
                changed[p] = {"old": old_v, "new": new_v}

        if opened or closed or changed:
            changed_hosts[ip] = {"opened": opened, "closed": closed, "changed": changed}

    return {
        "new_hosts": new_host_list,
        "down_hosts": down_host_list,
        "changed_hosts": changed_hosts,
    }


def is_empty(d: dict) -> bool:
    return (
        not d.get("new_hosts")
        and not d.get("down_hosts")
        and not d.get("changed_hosts")
    )
