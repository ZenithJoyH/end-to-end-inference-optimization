"""Conservative parsing of native accelerator snapshots on the Ansible controller.

Adapted from the model-adaptation project's accelerator parser at 586f1dc.
"""

from datetime import datetime, timezone
import re


TABLE_HEADERS = {
    "NVIDIA": "NVIDIA-SMI",
    "T-Head PPU": "PPU-SMI",
    "MetaX": "MX-SMI",
}
PCI_ADDRESS = re.compile(r"[0-9a-f]{4,8}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7](?=\s|$)", re.I)
MEMORY = re.compile(r"(\d+)\s*(?:MiB)?\s*/\s*(\d+)\s*MiB")
UTILIZATION = re.compile(r"(\d{1,3})\s*%(?=\s|$)")
PROCESS_HEADER = re.compile(r"\|\s*Process(?:es)?:\s*\|", re.I)
EMPTY_PROCESS_ROW = re.compile(r"\|\s*(?:No running processes found|No process found)\s*\|", re.I)
TABLE_SEPARATOR = re.compile(r"[+|][=+]+[+|]")
TABLE_END = re.compile(r"\+[-+]+\+")
STANDARD_PROCESS = re.compile(r"(\d+)\s+(?:(?:\d+|N/A)\s+(?:\d+|N/A)\s+)?(\d+)\s+[A-Z+]+\s+.+")
METAX_PROCESS = re.compile(r"(\d+)\s+(\d+)\s+.+\s+(?:\d+|N/A)(?:\s*MiB)?")


def table_cells(line):
    if line.startswith("|") and line.endswith("|"):
        return [cell.strip() for cell in line[1:-1].split("|")]
    return []


def process_snapshot(lines, platform):
    """Return positive PID observations and whether a complete table was read."""
    start = next((i for i, line in enumerate(lines) if TABLE_SEPARATOR.fullmatch(line)), None)
    if start is None:
        return {}, False

    parser = METAX_PROCESS if platform == "MetaX" else STANDARD_PROCESS
    pids = {}
    empty = False
    complete = True
    for line in lines[start + 1:]:
        if TABLE_END.fullmatch(line):
            return pids, complete and (empty != bool(pids))
        if EMPTY_PROCESS_ROW.fullmatch(line):
            empty = True
            continue
        cells = table_cells(line)
        match = parser.fullmatch(cells[0]) if len(cells) == 1 else None
        if match and int(match[2]) > 0:
            pids.setdefault(int(match[1]), set()).add(int(match[2]))
        else:
            complete = False
    return pids, False


def device_snapshot(lines, platform):
    devices = {}
    duplicate_table_row = False
    for i, line in enumerate(lines):
        cells = table_cells(line)
        if len(cells) < 3:
            continue
        identity = re.fullmatch(r"(\d+)\s+(.+)", cells[0])
        bus_column = len(cells) - 2
        bus_id = PCI_ADDRESS.match(cells[bus_column])
        if not identity or not bus_id:
            continue
        # Newer MetaX tables distinguish Board and GPU indices.
        if platform == "MetaX" and len(cells) == 4:
            gpu = re.match(r"\d+(?=\s|$)", cells[1])
            if not gpu:
                continue
            index = int(gpu[0])
        else:
            index = int(identity[1])
        if index in devices:
            duplicate_table_row = True
            continue
        next_cells = table_cells(lines[i + 1]) if i + 1 < len(lines) else []
        memory_column = bus_column if platform == "MetaX" else 1
        memory = MEMORY.fullmatch(next_cells[memory_column]) if len(next_cells) == len(cells) else None
        utilization_cell = cells[-1] if platform == "MetaX" else (
            next_cells[-1] if len(next_cells) == len(cells) else "")
        utilization = UTILIZATION.match(utilization_cell)
        used, total = map(int, memory.groups()) if memory else (None, None)
        valid_memory = used is not None and 0 <= used <= total and total > 0
        percent = int(utilization[1]) if utilization else None
        name = identity[2]
        if platform != "MetaX":
            name = re.sub(r"\s+(?:On|Off|N/A)$", "", name)
        devices[index] = {
            "index": index,
            "name": name,
            "pci_bus_id": bus_id[0].lower(),
            "memory_used_mib": used if valid_memory else None,
            "memory_total_mib": total if valid_memory else None,
            "utilization_percent": percent if percent is not None and percent <= 100 else None,
        }
    # A repeated device index can mean a changed table layout or multiple
    # snapshots mixed together. Avoid binding readings to an ambiguous device.
    return {} if duplicate_table_row else devices


def accelerator_snapshot(result, host, platform, command):
    stdout = result.get("stdout", "")
    lines = [line.strip() for line in stdout.splitlines()]
    rc = result.get("rc")
    combined = f"{stdout}\n{result.get('stderr', '')}".lower()
    asset_error = any(marker in combined for marker in (
        "match asset failed", "未发现匹配的资产",
    ))
    snapshot = {
        "host_alias": host,
        "platform": platform,
        "command": command,
        "reported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scope": "ssh_query_visible_devices_and_processes",
        "pid_namespace": "unverified_native_view",
        "return_code": rc,
        "query_status": "failed" if rc != 0 or asset_error else "succeeded",
        "format_status": "unknown",
        "devices": [],
    }
    header = TABLE_HEADERS.get(platform)
    if snapshot["query_status"] == "failed" or not header:
        return snapshot
    if not any(line.startswith(f"| {header} ") for line in lines):
        return snapshot
    process_start = next((i for i, line in enumerate(lines) if PROCESS_HEADER.fullmatch(line)), len(lines))
    devices = device_snapshot(lines[:process_start], platform)
    if not devices:
        return snapshot
    pids, process_complete = process_snapshot(lines[process_start + 1:], platform)
    # Unmapped PID rows can indicate an incomplete or mismatched device table.
    process_complete = process_complete and pids.keys() <= devices.keys()
    for index, device in sorted(devices.items()):
        observed_pids = sorted(pids.get(index, ()))
        utilization = device["utilization_percent"]
        device["observed_pids"] = observed_pids
        device["process_status"] = "present" if observed_pids else (
            "none_reported" if process_complete else "unknown")
        if observed_pids or (utilization is not None and utilization > 0):
            device["activity"] = "busy"
        elif utilization == 0 and process_complete:
            device["activity"] = "no_activity_observed"
        else:
            device["activity"] = "unknown"
        snapshot["devices"].append(device)
    snapshot["format_status"] = "recognized"
    return snapshot


class FilterModule:
    def filters(self):
        return {"accelerator_snapshot": accelerator_snapshot}
