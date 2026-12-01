#!/usr/bin/env python3
"""Case-scoped local records, compact views and portable backups; no remote IO."""
import argparse
from datetime import date
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import zipfile

import yaml

STAGES = ('baseline', 'optimize', 'acceptance')
IDENTITY_FIELDS = ('case_id', 'model', 'platform', 'host', 'baseline_id', 'topology')
START, END = '<!-- e2e:summary:start -->', '<!-- e2e:summary:end -->'

# A remote working directory is a user authorization, never an agent choice. Records
# stamped with this policy version must declare either a user-provided/inherited root
# with provenance, or an explicit local-only scope.
RECORDS_POLICY_VERSION = 2
REMOTE_SCOPES = ('remote', 'local-only')
REMOTE_ROOT_SOURCES = ('user', 'inherited')
REMOTE_DENY_ROOTS = frozenset({'/', '/root', '/home', '/Users', '/public-flash',
                               '/public-flash/jinghao', '/mnt', '/mnt/nfs', '/mnt/nfs/users',
                               '/data', '/opt', '/tmp', '/share', '/shared'})
REMOTE_HOME_ROOT = re.compile(r'^/(?:home|Users)/[^/]+$')
REMOTE_WEIGHT_ROOT = re.compile(r'^/public-flash/models/[^/]+$')
REMOTE_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


class UniqueLoader(yaml.SafeLoader):
    pass


def mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError(f'duplicate YAML key: {key}')
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)


def remote_path_problem(path, label='remote_work_root'):
    """Return why a path cannot be a remote task root, or None when it is acceptable."""
    if not isinstance(path, str) or not path.strip():
        return f'{label} must be a nonempty absolute path string'
    if not path.startswith('/'):
        return f'{label} must be absolute: {path!r}'
    if any(ch in path for ch in ('~', '$', '*', '?', '[', ']', '{', '}')):
        return f'{label} must not contain ~, environment variables or globs: {path!r}'
    parts = PurePosixPath(path).parts
    normalized = '/' + '/'.join(parts[1:]) if len(parts) > 1 else '/'
    if any(part in ('.', '..', '') for part in parts[1:]):
        return f'{label} must not contain . or .. segments: {path!r}'
    if normalized != path:
        return f'{label} must be a normalized path without trailing or duplicate separators: {path!r}'
    if normalized in REMOTE_DENY_ROOTS:
        return f'{label} is too broad to be a task directory: {normalized}'
    if REMOTE_HOME_ROOT.match(normalized):
        return f'{label} must name a task workspace, not a home directory root: {normalized}'
    if REMOTE_WEIGHT_ROOT.match(normalized):
        return f'{label} must not be a model weight root: {normalized}'
    if normalized.startswith('/public-flash/') and len(parts) < 4:
        return f'{label} under /public-flash must stay below the user workspace: {normalized}'
    return None


def validate_remote(state):
    """Validate the remote-workdir declaration of a record.

    Returns (problems, warnings). Problems make a policy-versioned record invalid; warnings
    flag legacy records and inherited roots that still need an explicit user confirmation.
    """
    problems, warnings = [], []
    policy = state.get('remote_policy_version')
    if policy is None:
        # Legacy records are never migrated implicitly: they may keep a remote root, but a root
        # without provenance still needs an explicit user confirmation before the next write.
        if 'remote_work_root' in state:
            source = state.get('remote_authorized_by')
            if source not in REMOTE_ROOT_SOURCES or not isinstance(state.get('remote_authorized_at'), str):
                warnings.append('legacy record declares remote_work_root without user-authorization '
                                'provenance; confirm the root with the user before the next remote write')
            elif source == 'inherited':
                warnings.append('legacy record inherits its remote root; confirm with the user before '
                                'creating new remote directories')
        return problems, warnings
    if type(policy) is not int or policy < RECORDS_POLICY_VERSION:
        return [f'remote_policy_version must be an integer >= {RECORDS_POLICY_VERSION}'], warnings
    scope = state.get('remote_scope')
    if scope not in REMOTE_SCOPES:
        return ['remote_policy_version 2 requires remote_scope: remote|local-only; the agent may not '
                'leave the remote decision implicit'], warnings
    root = state.get('remote_work_root')
    if scope == 'local-only':
        if root not in (None, ''):
            problems.append('remote_scope local-only requires remote_work_root: null')
        return problems, warnings
    problem = remote_path_problem(root)
    if problem:
        return problems + [problem], warnings
    source = state.get('remote_authorized_by')
    if source not in REMOTE_ROOT_SOURCES:
        problems.append('remote_work_root requires remote_authorized_by: user|inherited; an agent may '
                        'not choose a remote working directory on its own')
    elif source == 'inherited':
        origin = state.get('remote_inherited_from')
        if not isinstance(origin, str) or not origin.strip():
            problems.append('remote_authorized_by: inherited requires remote_inherited_from '
                            '(origin case id or record path)')
        else:
            warnings.append(f'remote root inherited from {origin}; confirm with the user before '
                            'creating new remote directories')
    authorized_at = state.get('remote_authorized_at')
    if not isinstance(authorized_at, str) or not REMOTE_DATE.match(authorized_at):
        problems.append('remote_work_root requires remote_authorized_at: YYYY-MM-DD')
    case_dir = state.get('remote_case_dir')
    if case_dir not in (None, ''):
        problem = remote_path_problem(case_dir, 'remote_case_dir')
        if problem:
            problems.append(problem)
        elif case_dir == root:
            problems.append('remote_case_dir must be a case subdirectory, not the work root itself')
        elif not case_dir.startswith(root.rstrip('/') + '/'):
            problems.append(f'remote_case_dir must live under remote_work_root: {case_dir}')
    if state.get('remote_root_verified') is True and not isinstance(state.get('remote_verified_at'), str):
        problems.append('remote_root_verified requires remote_verified_at')
    return problems, warnings


def remote_declaration(remote, authorized_at=None):
    """Build and validate the policy block written into every stage of a new case."""
    if not isinstance(remote, dict) or remote.get('scope') not in REMOTE_SCOPES:
        raise ValueError("remote declaration requires an explicit scope: remote|local-only")
    value = {'remote_policy_version': RECORDS_POLICY_VERSION, 'remote_scope': remote['scope']}
    if remote['scope'] == 'local-only':
        value['remote_work_root'] = None
        return value
    value['remote_work_root'] = remote.get('work_root')
    value['remote_authorized_by'] = remote.get('authorized_by')
    if remote.get('inherited_from'):
        value['remote_inherited_from'] = remote['inherited_from']
    value['remote_authorized_at'] = (authorized_at or remote.get('authorized_at')
                                     or date.today().isoformat())
    problems, _ = validate_remote(value)
    if problems:
        raise ValueError('; '.join(problems))
    return value


def load(path):
    value = yaml.load(Path(path).read_text(), Loader=UniqueLoader)
    if not isinstance(value, dict) or type(value.get('schema_version')) is not int:
        raise ValueError('state requires a mapping and integer schema_version')
    if value['schema_version'] == 4:
        identity = value.get('identity', {})
        if not isinstance(identity, dict) or any(not isinstance(identity.get(k), str) or not identity[k].strip()
                                                for k in IDENTITY_FIELDS):
            raise ValueError('schema 4 requires case/model/platform/host/baseline/topology identity')
        if value.get('stage') not in STAGES or not isinstance(value.get('current'), dict):
            raise ValueError('schema 4 requires stage and current mapping')
        if not isinstance(value.get('experiments'), list):
            raise ValueError('schema 4 requires experiments list')
        ids = set()
        for row in value['experiments']:
            if not isinstance(row, dict):
                raise ValueError('experiment rows must be mappings')
            identifier = row.get('experiment_id')
            if not isinstance(identifier, str) or not identifier.strip() or identifier in ids:
                raise ValueError('experiment IDs must be nonempty and unique')
            ids.add(identifier)
        if not isinstance(value.get('metrics', []), list):
            raise ValueError('metrics must be a list')
        for row in value.get('metrics', []):
            fields = ('scenario_id', 'role', 'metric', 'unit', 'scope')
            if not isinstance(row, dict) or any(not isinstance(row.get(k), str) or not row[k].strip() for k in fields):
                raise ValueError('metric rows require scenario, role, metric, unit and scope')
            number = row.get('value')
            if 'value' not in row or (number is not None and
                    (type(number) not in (int, float) or not math.isfinite(number))):
                raise ValueError('metric value must be finite or explicitly null')
        problems, _ = validate_remote(value)
        if problems:
            raise ValueError('remote declaration invalid: ' + '; '.join(problems))
    return value


def init_case(directory, identity, *, remote):
    """Create a new case. The remote working directory is a user decision and cannot be omitted."""
    directory = Path(directory)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', identity['case_id']):
        raise ValueError('case-id must be a safe directory identifier')
    if directory.name != identity['case_id']:
        raise ValueError('root directory basename must equal case-id')
    if any(not isinstance(identity.get(k), str) or not identity[k].strip() for k in IDENTITY_FIELDS):
        raise ValueError('all identity fields are required, including explicit topology')
    declaration = remote_declaration(remote)
    directory.mkdir(parents=True, exist_ok=False)
    for stage in STAGES:
        folder = directory / stage
        folder.mkdir()
        value = {'schema_version': 4, 'identity': identity, 'stage': stage,
                 'current': {'status': 'not_run', 'candidate': None, 'next_action': None},
                 'experiments': [], 'metrics': []}
        value.update(declaration)
        (folder / 'state.yml').write_text(yaml.safe_dump(value, allow_unicode=True, sort_keys=False))
        (folder / 'README.md').write_text(f'# {identity["case_id"]} / {stage}\n\n{START}\n{END}\n')
        render(folder / 'state.yml', folder / 'README.md')
    (directory / 'README.md').write_text('# ' + identity['case_id'] + '\n\n' + '\n'.join(
        f'- [{s}]({s}/README.md)' for s in STAGES) + '\n')


def summary(path, *, full=False):
    state = load(path)
    if state['schema_version'] == 4:
        identity, current = state['identity'], state['current']
        warnings = []
    else:
        # Expose ambiguity instead of silently merging legacy TP/Host cases.
        identity = {k: state.get(k) for k in IDENTITY_FIELDS}
        current = {k: state.get(k) for k in ('status', 'current_target_scenario_id', 'current_candidate', 'next_action')}
        warnings = ['legacy record: verify the selected case before changing or resuming it']
        if state.get('active_case_id') not in (None, state.get('case_id')):
            warnings.append(f"case_id={state.get('case_id')} differs from active_case_id={state['active_case_id']}")
    details = {'state': str(Path(path).resolve()), 'pointer': '/current' if state['schema_version'] == 4 else ''}
    omitted = []
    if not full:
        fields = ('status', 'candidate', 'current_candidate', 'next_action', 'scenario_id',
                  'current_target_scenario_id', 'phase', 'latest_planning', 'blocking_reason')
        omitted = [key for key in current if key not in fields]
        compact = {}
        for key, value in current.items():
            if key not in fields:
                continue
            pointer = details['pointer'] + '/' + key.replace('~', '~0').replace('/', '~1')
            if isinstance(value, (dict, list)):
                compact[key] = {'state_pointer': pointer, 'entries': len(value),
                                'type': 'mapping' if isinstance(value, dict) else 'list'}
            elif isinstance(value, str) and len(value) > 1200:
                compact[key] = {'preview': value[:1200], 'truncated': True, 'state_pointer': pointer}
            else:
                compact[key] = value
        current = compact
    return {'identity': identity, 'stage': state.get('stage'), 'current': current,
            'experiment_count': len(state.get('experiments', [])), 'warnings': warnings,
            'details': {**details, 'omitted_current_fields': omitted}}


def pointer_parts(pointer):
    if not isinstance(pointer, str) or (pointer and not pointer.startswith('/')):
        raise ValueError('pointer must be an absolute JSON Pointer, or empty for the whole record')
    if re.search(r'~(?![01])', pointer):
        raise ValueError('invalid JSON Pointer escape')
    return [part.replace('~1', '/').replace('~0', '~') for part in pointer[1:].split('/')] if pointer else []


def read_detail(path, pointer):
    """Read one state field, following checksum-bound archived detail references."""
    value = load(path)
    archives = {}
    resolving = set()

    def expand(item):
        if isinstance(item, dict) and '$external_record' in item:
            ref = item['$external_record']
            if (not isinstance(ref, dict) or any(not isinstance(ref.get(k), str)
                    for k in ('path', 'sha256', 'pointer'))):
                raise ValueError('invalid external record reference')
            archive = Path(ref['path'])
            if not archive.is_absolute() or not archive.is_file():
                raise ValueError('external record requires an existing absolute path')
            key = (str(archive.resolve()), ref.get('sha256'), ref.get('pointer'))
            if key in resolving:
                raise ValueError('cyclic external record reference')
            if key[:2] not in archives:
                data = archive.read_bytes()
                if hashlib.sha256(data).hexdigest() != ref.get('sha256'):
                    raise ValueError(f'external record checksum mismatch: {archive}')
                archives[key[:2]] = yaml.load(data, Loader=UniqueLoader)
            resolving.add(key)
            try:
                resolved = expand(descend(archives[key[:2]], pointer_parts(ref['pointer'])))
                for name, preview in item.items():
                    if name == '$external_record':
                        continue
                    if (not isinstance(resolved, dict) or name not in resolved
                            or type(preview) is not type(resolved[name]) or preview != resolved[name]):
                        raise ValueError(
                            f'immutable archived summary differs: {ref["pointer"]}/{name}; '
                            'restore the complete field or create a new receipt before editing')
                return resolved
            finally:
                resolving.remove(key)
        return item

    def descend(item, parts):
        for part in parts:
            item = expand(item)
            if isinstance(item, list) and re.fullmatch(r'0|[1-9][0-9]*', part):
                try: item = item[int(part)]
                except IndexError as exc: raise ValueError(f'pointer list index missing: {part}') from exc
            elif isinstance(item, dict) and part in item:
                item = item[part]
            else:
                raise ValueError(f'pointer field missing: {part}')
        return item

    return expand(descend(value, pointer_parts(pointer)))


def cell(value):
    if value is None:
        return '—'
    if not isinstance(value, (str, int, float, bool)):
        value = json.dumps(value, ensure_ascii=False, default=str)
    return str(value).replace('|', '\\|').replace('\n', ' ')


def render(state_path, output):
    state = load(state_path)
    if state['schema_version'] != 4:
        raise ValueError('legacy records are summary-only; migrate explicitly before rendering')
    lines = [START, '', f"- 案例：{cell(state['identity']['case_id'])}",
             f"- 当前状态：{cell(state['current'].get('status'))}",
             f"- 当前候选：{cell(state['current'].get('candidate'))}",
             f"- 下一步：{cell(state['current'].get('next_action'))}", '',
             '| 实验 | 状态/决定 | 场景 | 文档 |', '|---|---|---|---|']
    for row in state['experiments']:
        name = row.get('document')
        if not isinstance(name, str) or Path(name).name != name or not name.endswith('.md'):
            raise ValueError('experiment document must be a direct Markdown filename')
        lines.append('| ' + ' | '.join(cell(v) for v in
            (row.get('experiment_id'), row.get('decision', row.get('status')), row.get('scenario_id'))) +
            f' | [{cell(name)}]({name}) |')
    lines += ['', '| 场景 | 角色 | 指标 | 数值 | 单位 | 范围 |', '|---|---|---|---|---|---|']
    for row in state.get('metrics', []):
        if any(k not in row for k in ('scenario_id', 'role', 'metric', 'value', 'unit', 'scope')):
            raise ValueError('metric rows require scenario/role/metric/value/unit/scope')
        lines.append('| ' + ' | '.join(cell(row[k]) for k in
                     ('scenario_id', 'role', 'metric', 'value', 'unit', 'scope')) + ' |')
    lines += ['', END]
    output = Path(output)
    text = output.read_text() if output.exists() else START + '\n' + END + '\n'
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) >= text.index(END):
        raise ValueError('README needs exactly one ordered managed summary block; human prose is never replaced')
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    output.write_text(before + '\n'.join(lines) + after)


def export_records(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    if not root.is_dir() or output.is_relative_to(root):
        raise ValueError('choose an existing records root and an output outside that root')
    files = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise ValueError(f'records backup refuses symlinks: {p}')
        if p.is_file() and p.suffix in ('.md', '.yml', '.yaml'):
            data = p.read_bytes()
            files[p.relative_to(root).as_posix()] = data
    if not files:
        raise ValueError('no Markdown/YAML records to export')
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr('records/' + name, data)
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    return {'archive': str(output), 'files': len(files), 'sha256': hashlib.sha256(output.read_bytes()).hexdigest()}


def restore_records(archive_path, destination):
    destination = Path(destination)
    if destination.exists():
        raise ValueError('restore requires a new directory; merge into active cases only after review')
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or sum(i.file_size for i in archive.infolist()) > 100 * 1024 * 1024:
            raise ValueError('duplicate entries or record backup larger than 100 MiB')
        manifest = json.loads(archive.read('manifest.json'))
        if not isinstance(manifest, dict) or not manifest:
            raise ValueError('missing record manifest')
        if set(names) != {'manifest.json', *('records/' + name for name in manifest)}:
            raise ValueError('archive entries differ from manifest')
        contents = {}
        for name, digest in manifest.items():
            path = PurePosixPath(name)
            if (path.is_absolute() or name != path.as_posix() or '..' in path.parts or '\\' in name
                    or path.suffix not in ('.md', '.yml', '.yaml')):
                raise ValueError('unsafe or non-record archive entry')
            data = archive.read('records/' + name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f'backup checksum mismatch: {name}')
            contents[name] = data
    destination.mkdir(parents=True, exist_ok=False)
    for name, data in contents.items():
        p = destination / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return {'destination': str(destination), 'files': len(contents)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='operation', required=True)
    init = commands.add_parser('init', help='create a new case; existing records are never migrated implicitly')
    init.add_argument('--root', required=True, type=Path)
    for name in IDENTITY_FIELDS:
        init.add_argument('--' + name.replace('_', '-'), required=True)
    init.add_argument('--remote-scope', required=True, choices=REMOTE_SCOPES,
                      help='remote: the user gave/confirmed a root; local-only: no remote writes this case')
    init.add_argument('--remote-work-root',
                      help='absolute path the USER specified or confirmed on the target host')
    init.add_argument('--remote-authorized-by', choices=REMOTE_ROOT_SOURCES,
                      help='user: given for this task; inherited: a root the user already authorized')
    init.add_argument('--remote-inherited-from', help='origin case id or record path for an inherited root')
    init.add_argument('--remote-authorized-at', help='YYYY-MM-DD when the user authorized the root')
    for operation in ('summary', 'render'):
        sub = commands.add_parser(operation)
        sub.add_argument('--state', required=True, type=Path)
        if operation == 'render': sub.add_argument('--output', required=True, type=Path)
        else: sub.add_argument('--full', action='store_true', help='include the complete current mapping')
    detail = commands.add_parser('detail', help='read an exact field, verifying archived detail hashes')
    detail.add_argument('--state', required=True, type=Path)
    detail.add_argument('--pointer', required=True, help='JSON Pointer such as /experiments/0/result')
    export = commands.add_parser('export')
    export.add_argument('--root', required=True, type=Path)
    export.add_argument('--output', required=True, type=Path)
    restore = commands.add_parser('restore')
    restore.add_argument('--archive', required=True, type=Path)
    restore.add_argument('--destination', required=True, type=Path)
    args = p.parse_args()
    try:
        if args.operation == 'init':
            init_case(args.root, {k: getattr(args, k) for k in IDENTITY_FIELDS},
                      remote={'scope': args.remote_scope, 'work_root': args.remote_work_root,
                              'authorized_by': args.remote_authorized_by,
                              'inherited_from': args.remote_inherited_from,
                              'authorized_at': args.remote_authorized_at})
            result = {'created': str(args.root)}
        elif args.operation == 'summary': result = summary(args.state, full=args.full)
        elif args.operation == 'detail': result = read_detail(args.state, args.pointer)
        elif args.operation == 'render':
            render(args.state, args.output)
            result = {'updated': str(args.output)}
        elif args.operation == 'export': result = export_records(args.root, args.output)
        else: result = restore_records(args.archive, args.destination)
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    except (OSError, ValueError, KeyError, yaml.YAMLError, zipfile.BadZipFile) as exc:
        p.exit(2, f'incomplete: {exc}\n')


if __name__ == '__main__': main()
