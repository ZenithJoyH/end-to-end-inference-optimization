"""Collect Python candidates and Linux process identity or selected mappings.

Adapted from the model-adaptation project's runtime probe at 586f1dc.
"""

import argparse
from datetime import datetime, timezone
import fnmatch
import hashlib
from importlib import metadata, util
import json
import os
from pathlib import Path
import platform
import re
import sys
import sysconfig
from urllib.parse import unquote, urlsplit


def editable_source(distribution):
    """Expose only a local editable path, never the original direct URL."""
    try:
        record = json.loads(distribution.read_text("direct_url.json") or "{}")
        if record["dir_info"]["editable"] is not True:
            return None
        source = urlsplit(record["url"])
        if (source.scheme == "file" and source.netloc in ("", "localhost")
                and not source.query and not source.fragment):
            path = unquote(source.path)
            if os.path.isabs(path) and "\0" not in path:
                return path
    except (AttributeError, KeyError, OSError, TypeError, ValueError):
        pass
    return None


def distribution_evidence(name):
    try:
        distribution = metadata.distribution(name)
        installed_name = distribution.metadata["Name"]
        version = distribution.version
    except (metadata.PackageNotFoundError, OSError, ValueError):
        return {"requested": name, "status": "unknown"}
    if not installed_name or not version:
        return {"requested": name, "status": "unknown"}
    try:
        metadata_files = [str(distribution.locate_file(path)) for path in distribution.files or ()
                          if path.name in {"METADATA", "PKG-INFO"}
                          and path.parent.suffix in {".dist-info", ".egg-info"}]
    except (OSError, ValueError):
        metadata_files = []
    return {"requested": name, "status": "found", "name": installed_name, "version": version,
            "installation_root": str(distribution.locate_file("")),
            "metadata_files": metadata_files, "editable_source": editable_source(distribution)}


def module_candidate(name):
    if not name.isidentifier():
        raise ValueError("--module requires a top-level module name")
    # Looking up a top-level spec does not import that module or a parent package.
    try:
        spec = util.find_spec(name)
    except (ImportError, OSError, ValueError):
        spec = None
    if spec is None:
        return {"module": name, "status": "unknown"}
    return {"module": name, "status": "candidate", "origin": spec.origin,
            "search_locations": list(spec.submodule_search_locations or ())}


def python_evidence(distributions, modules):
    return {
        "kind": "python_installation",
        "interpreter": {"executable": sys.executable or None,
                        "real_path": os.path.realpath(sys.executable) if sys.executable else None,
                        "implementation": sys.implementation.name, "version": platform.python_version(),
                        "soabi": sysconfig.get_config_var("SOABI"), "cache_tag": sys.implementation.cache_tag},
        "distributions": [distribution_evidence(name) for name in distributions],
        "module_candidates": [module_candidate(name) for name in modules],
    }


def read_process_identity(proc_root, pid):
    directory = proc_root / str(pid)
    boot_id = (proc_root / "sys/kernel/random/boot_id").read_text().strip()
    prefix, separator, fields = (directory / "stat").read_bytes().rpartition(b") ")
    fields = fields.split()
    if not separator or not prefix.startswith(f"{pid} (".encode()) or len(fields) < 20:
        raise ValueError("PID stat is missing its identity fields")
    try:
        start_ticks = int(fields[19])
    except ValueError:
        raise ValueError("PID stat start ticks are invalid") from None
    cmdline = (directory / "cmdline").read_bytes()
    if not cmdline:
        raise ValueError("PID command line is empty")
    return {"boot_id": boot_id, "start_ticks": start_ticks,
            "cmdline_sha256": hashlib.sha256(cmdline).hexdigest()}


def optional_text(path):
    try:
        return os.readlink(path)
    except OSError:
        return None


def process_namespace(proc_root, pid):
    directory = proc_root / str(pid)
    try:
        status = (directory / "status").read_text()
    except OSError:
        status = ""
    match = re.search(r"^NSpid:[ \t]+([1-9][0-9]*(?:[ \t]+[1-9][0-9]*)*)$", status, re.M)
    namespace_pids = list(map(int, match[1].split())) if match else None
    if namespace_pids and namespace_pids[0] != pid:
        namespace_pids = None
    return {"pids_from_procfs_to_innermost": namespace_pids,
            "target_pid_namespace": optional_text(directory / "ns/pid"),
            "observer_pid_namespace": optional_text(proc_root / "self/ns/pid")}


def rank_environment(proc_root, pid):
    """Read only numeric rank hints; never emit the process environment."""
    try:
        with (proc_root / str(pid) / "environ").open("rb") as stream:
            raw = stream.read(1024 * 1024 + 1)
    except OSError:
        return {}
    if len(raw) > 1024 * 1024:
        return {}
    hints = {}
    for name in ("RANK", "LOCAL_RANK", "WORLD_SIZE"):
        prefix = name.encode() + b"="
        values = [entry[len(prefix):] for entry in raw.split(b"\0") if entry.startswith(prefix)]
        if len(values) == 1 and re.fullmatch(rb"[0-9]{1,9}", values[0]):
            hints[name] = int(values[0])
    return hints


def observe_process(pid, *, proc_root=Path("/proc")):
    if pid <= 0:
        raise ValueError("PID must be positive")
    identity = read_process_identity(proc_root, pid)
    namespace = process_namespace(proc_root, pid)
    ranks = rank_environment(proc_root, pid)
    if read_process_identity(proc_root, pid) != identity:
        raise ValueError("PID identity changed during observation")
    return {"kind": "process_identity", "pid": pid, "process_identity": identity,
            "pid_namespace": namespace, "rank_environment_hints": ranks}


def mapping_visibility(process_root, path, device, inode, deleted):
    if deleted:
        return "deleted"
    # Linux maps escapes newlines as \012, which is ambiguous with a literal \012.
    if "\\012" in path:
        return "unknown"
    try:
        info = (process_root / path.lstrip("/")).stat()
    except OSError:
        return "unavailable"
    if (os.major(info.st_dev), os.minor(info.st_dev), info.st_ino) != (*device, inode):
        return "different_file"
    return "visible"


def process_mappings(pid, expected, namespace, libraries, *, proc_root=Path("/proc")):
    if (pid <= 0 or expected["start_ticks"] <= 0
            or not re.fullmatch(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", expected["boot_id"])
            or not re.fullmatch(r"[0-9a-f]{64}", expected["cmdline_sha256"])):
        raise ValueError("expected a positive PID and complete boot/start/command identity")
    if not libraries or any(not re.fullmatch(r"[A-Za-z0-9_.+-][A-Za-z0-9_.+?*-]*", name)
                            for name in libraries):
        raise ValueError("--library requires a basename or a basename pattern with a literal first character")
    if not re.fullmatch(r"pid:\[[1-9][0-9]*\]", namespace):
        raise ValueError("expected the observed target PID namespace (pid:[inode])")

    directory = proc_root / str(pid)
    def bound():
        return (read_process_identity(proc_root, pid) == expected
                and optional_text(directory / "ns/pid") == namespace)

    if not bound():
        raise ValueError("PID identity or namespace differs before reading maps")
    selected = {name: {} for name in libraries}
    deleted_suffix = b" (deleted)"
    with (directory / "maps").open("rb") as stream:
        for line in stream:
            fields = line.rstrip(b"\n").split(None, 5)
            if len(fields) != 6 or not fields[5].startswith(b"/"):
                continue
            raw_path = fields[5]
            deleted = raw_path.endswith(deleted_suffix)
            path = os.fsdecode(raw_path[:-len(deleted_suffix)] if deleted else raw_path)
            basename = os.path.basename(path)
            matching = [name for name in selected if fnmatch.fnmatchcase(basename, name)]
            if not matching:
                continue
            device = tuple(int(part, 16) for part in fields[3].split(b":"))
            inode = int(fields[4])
            key = (path, deleted, device, inode)
            if key in selected[matching[0]]:
                continue
            visibility = mapping_visibility(directory / "root", path, device, inode, deleted)
            for name in matching:
                selected[name][key] = {"path": path, "deleted": deleted, "path_visibility": visibility}

    if not bound():
        raise ValueError("PID identity or namespace differs after reading maps")
    return {"kind": "process_mappings", "pid": pid, "process_identity": expected,
            "target_pid_namespace": namespace,
            "observation_boundary": "selected mapped files; operator dispatch unverified",
            "libraries": [{"selector": name, "status": "mapped" if records else "not_observed",
                           "mappings": list(records.values())} for name, records in selected.items()]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    python = subcommands.add_parser("python", help="metadata and candidates for the current interpreter")
    python.add_argument("--distribution", action="append", default=[])
    python.add_argument("--module", action="append", default=[], help="top-level module name")
    identity_mode = subcommands.add_parser("identity", help="bind a PID in the current Linux /proc view")
    maps = subcommands.add_parser("maps", help="selected mappings for an already bound PID")
    for mode in (identity_mode, maps):
        mode.add_argument("--pid", type=int, required=True)
        mode.add_argument("--host", required=True, help="verified inventory alias")
        mode.add_argument("--container", required=True, help="verified runtime container ID")
        mode.add_argument("--pid-scope", required=True, choices=("host", "container"),
                          help="operator-verified namespace of /proc used for the PID")
    maps.add_argument("--boot-id", required=True)
    maps.add_argument("--start-ticks", type=int, required=True)
    maps.add_argument("--cmdline-sha256", required=True)
    maps.add_argument("--pid-namespace", required=True)
    maps.add_argument("--library", required=True, action="append",
                      help="basename or basename pattern with * and ? after a literal first character")
    args = parser.parse_args()
    try:
        if args.command == "python":
            result = python_evidence(args.distribution, args.module)
        elif args.command == "identity":
            result = observe_process(args.pid)
        else:
            identity = {"boot_id": args.boot_id, "start_ticks": args.start_ticks,
                        "cmdline_sha256": args.cmdline_sha256}
            result = process_mappings(args.pid, identity, args.pid_namespace, args.library)
        if args.command in ("identity", "maps"):
            result["declared_scope"] = {"host": args.host, "container": args.container, "pid_scope": args.pid_scope}
    except (OSError, ValueError) as exc:
        parser.exit(1, f"runtime evidence unavailable: {exc}\n")
    result["observed_at"] = datetime.now(timezone.utc).isoformat()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
