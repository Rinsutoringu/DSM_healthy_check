"""Remote disk enumeration and raw SMART data collection."""

from __future__ import annotations

import json
import re
import shlex
from typing import Any, Iterable

from .ssh_client import SshSession, SshSessionError


LS_COMMAND = "ls /dev/sd? /dev/nvme?n1 2>/dev/null"
SMARTCTL_COMMAND = "/usr/bin/smartctl"
_DEVICE_RE = re.compile(r"^/dev/(?:sd[a-z]+|nvme\d+n\d+)$")


def parse_device_list(output: str) -> list[str]:
    """Parse actual device paths from ``ls`` output, preserving its order."""

    devices: list[str] = []
    for line in output.splitlines():
        for token in line.split():
            device = token.strip()
            if _DEVICE_RE.fullmatch(device) and device not in devices:
                devices.append(device)
    return devices


def parse_smart_info(output: str) -> dict[str, Any]:
    """Extract the stable fields from ``smartctl -i`` text."""

    values: dict[str, Any] = {
        "model": None,
        "serial": None,
        "capacity": None,
        "smart_supported": False,
    }
    patterns = {
        "model": r"^\s*(?:Device Model|Model Family|Model Number|Product):\s*(.+?)\s*$",
        "serial": r"^\s*Serial Number:\s*(.+?)\s*$",
        "capacity": r"^\s*(?:User Capacity|Namespace 1 Size/Capacity):\s*(.+?)\s*$",
        "smart": r"^\s*SMART support is:\s*(.+?)\s*$",
    }
    for line in output.splitlines():
        for field, pattern in patterns.items():
            match = re.match(pattern, line, re.IGNORECASE)
            if not match:
                continue
            value = match.group(1).strip()
            if field == "smart":
                values["smart_supported"] = value.lower().startswith(("enabled", "available"))
            else:
                values[field] = value
    return values


def _combined_output(stdout: str, stderr: str) -> str:
    if stdout and stderr:
        return f"{stdout}\n{stderr}"
    return stdout or stderr


def _display_name(device: str, info: dict[str, Any]) -> str:
    name = device.rsplit("/", 1)[-1]
    model = info.get("model")
    serial = info.get("serial")
    suffix = " - " + str(model) if model else ""
    if serial:
        suffix += f" ({serial})"
    return name + suffix


def collect_disks(
    host: str,
    port: int,
    username: str,
    password: str,
    devices: Iterable[str] | None = None,
) -> list[dict[str, Any]]:
    """Collect disk summaries and raw SMART data for one SSH host.

    ``devices`` restricts the result to the requested paths.  When it is
    empty or ``None``, all discovered SMART-capable disks are queried.
    Each result contains a ``summary`` dictionary matching ``DiskSummary``
    fields, plus raw ``health_output`` and ``smart_data`` fields for the
    downstream parser.
    """

    requested = {device for device in (devices or ()) if _DEVICE_RE.fullmatch(device)}
    with SshSession(host, port, username, password) as session:
        listing = session.run(LS_COMMAND)
        discovered = parse_device_list(listing.stdout)
        results: list[dict[str, Any]] = []
        for device in discovered:
            if requested and device not in requested:
                continue
            try:
                info_result = session.run_sudo(
                    f"{SMARTCTL_COMMAND} -i {shlex.quote(device)}"
                )
                info_text = _combined_output(info_result.stdout, info_result.stderr)
                info = parse_smart_info(info_text)
            except SshSessionError as exc:
                info = {
                    "model": None,
                    "serial": None,
                    "capacity": None,
                    "smart_supported": False,
                }
                info_error = str(exc)
            else:
                info_error = None
            summary = {
                "device": device,
                "model": info["model"],
                "serial": info["serial"],
                "capacity": info["capacity"],
                "smart_supported": info["smart_supported"],
                "display_name": _display_name(device, info),
            }
            item: dict[str, Any] = {
                "summary": summary,
                "health_output": None,
                "smart_data": {"raw_json": None, "raw_text": None},
                "error": info_error,
            }
            if info["smart_supported"]:
                try:
                    health = session.run_sudo(
                        f"{SMARTCTL_COMMAND} -H {shlex.quote(device)}"
                    )
                    item["health_output"] = _combined_output(
                        health.stdout, health.stderr
                    )

                    json_result = session.run_sudo(
                        f"{SMARTCTL_COMMAND} -A -j {shlex.quote(device)}"
                    )
                    raw_json = json_result.stdout.strip()
                    try:
                        json.loads(raw_json)
                        json_ok = bool(raw_json)
                    except (json.JSONDecodeError, TypeError):
                        json_ok = False
                    if json_ok:
                        item["smart_data"]["raw_json"] = json_result.stdout
                    else:
                        text_result = session.run_sudo(
                            f"{SMARTCTL_COMMAND} -A {shlex.quote(device)}"
                        )
                        item["smart_data"]["raw_text"] = _combined_output(
                            text_result.stdout, text_result.stderr
                        )
                except SshSessionError as exc:
                    item["error"] = str(exc)
            results.append(item)
    return results
