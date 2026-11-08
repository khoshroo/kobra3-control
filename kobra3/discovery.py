"""Finding Kobra printers on the local network.

The printer answers ``GET http://<ip>:18910/info`` without authentication, so discovery is a
fast parallel probe of every address in the computer's own IPv4 subnets (capped at /22 so a
large network doesn't turn into thousands of requests).
"""
from __future__ import annotations

import ipaddress
import json
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from .lan import HTTP_PORT, get_info


@dataclass
class Printer:
    ip: str
    name: str
    model: str
    serial: str
    mode: str  # "lan" or "cloud"

    @classmethod
    def from_info(cls, ip: str, info: dict) -> "Printer":
        return cls(ip=info.get("ip") or ip, name=info.get("deviceName", "Kobra"),
                   model=info.get("modelName", ""), serial=info.get("cn", ""), mode=info.get("ctrlType", ""))


def local_networks(max_prefix: int = 22) -> list[ipaddress.IPv4Network]:
    """IPv4 networks of the computer's interfaces, skipping loopback/docker/VPN-style links."""
    nets = []
    try:
        out = json.loads(subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, text=True,
                                        timeout=5).stdout or "[]")
        for iface in out:
            name = iface.get("ifname", "")
            if name == "lo" or name.startswith(("docker", "br-", "veth", "tun", "tap", "virbr", "wg")):
                continue
            if "UP" not in iface.get("flags", []):
                continue
            for a in iface.get("addr_info", []):
                net = ipaddress.ip_network(f"{a['local']}/{max(a['prefixlen'], max_prefix)}", strict=False)
                if net not in nets:
                    nets.append(net)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    if not nets:  # fallback: the address used for the default route, as a /24
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("10.255.255.255", 1))
                nets.append(ipaddress.ip_network(f"{s.getsockname()[0]}/24", strict=False))
        except OSError:
            pass
    return nets


def probe(ip: str, timeout: float = 1.5) -> Printer | None:
    """Return a Printer if ``ip`` answers like a Kobra, else None."""
    try:
        with socket.create_connection((ip, HTTP_PORT), timeout=timeout):
            pass
        info = get_info(ip, timeout=timeout * 2, retries=1)
    except (OSError, ValueError):
        return None
    if "modelId" not in info or "cn" not in info:
        return None
    return Printer.from_info(ip, info)


def discover(hint_ip: str | None = None, timeout: float = 1.5) -> list[Printer]:
    """All Kobra printers reachable on the local networks. ``hint_ip`` (last known address) is tried first."""
    if hint_ip:
        p = probe(hint_ip, timeout)
        if p:
            return [p]
    ips = [str(h) for net in local_networks() for h in net.hosts()]
    with ThreadPoolExecutor(max_workers=128) as pool:
        found = [p for p in pool.map(lambda ip: probe(ip, timeout), ips) if p]
    seen, unique = set(), []
    for p in found:
        if p.serial not in seen:
            seen.add(p.serial)
            unique.append(p)
    return unique


def find_printer(ip: str | None, serial: str | None) -> Printer | None:
    """The configured printer: at its saved address, or found again by serial if its IP changed."""
    if ip:
        p = probe(ip)
        if p and (not serial or p.serial == serial):
            return p
    for p in discover():
        if not serial or p.serial == serial:
            return p
    return None
