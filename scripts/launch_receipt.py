#!/usr/bin/env python3
"""Bind an optional journal registration to one existing single-host runner."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re

import agent_step


RUN_ID = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}')
PYTHON = re.compile(r'python(?:3(?:\.\d+)?)?')
PERF_REQUIRED = {'--config', '--service-manifest', '--role', '--run-id', '--output-dir'}
PERF_OPTIONAL = {'--accuracy-gate', '--comparison-contract', '--scope', '--client-probe-timeout'}
ACCURACY_REQUIRED = {'--config', '--contract', '--service-manifest', '--evaluation-inspect'}


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode('ascii')).hexdigest()


def canonical_path(value):
    if not isinstance(value, str) or '\0' in value:
        raise ValueError('launch paths must be explicit absolute paths')
    path = Path(value)
    if path.anchor != '/' or '..' in path.parts or str(path) != value:
        raise ValueError('launch paths must be canonical absolute paths')
    return path.resolve()


def native_options(argv, cwd, capability, selection):
    if (not isinstance(argv, list) or len(argv) < 4 or len(argv) % 2
            or any(not isinstance(value, str) or not value or '\0' in value for value in argv)):
        raise ValueError('freeze the exact native Python argv with separate option values')
    python = Path(argv[0])
    if not PYTHON.fullmatch(python.name) or (python.parent != Path('.') and not python.is_absolute()):
        raise ValueError('expected a Python interpreter name or verified absolute Python path')
    if capability == 'e2e/performance':
        entry = 'evaluation/performance/vllm_perf.py'
        required, allowed = PERF_REQUIRED, PERF_REQUIRED | PERF_OPTIONAL
    elif capability == 'e2e/accuracy' and selection == 'formal-gate':
        entry = 'evaluation/accuracy/formal_accuracy.py'
        required = allowed = ACCURACY_REQUIRED
    else:
        raise ValueError('launch registration supports configured vLLM benchmarks and formal accuracy')
    if (cwd / argv[1]).resolve() != (cwd / entry).resolve():
        raise ValueError(f'expected the native launcher {entry}')
    pairs = list(zip(argv[2::2], argv[3::2]))
    options = dict(pairs)
    if not required <= options.keys() <= allowed or len(options) != len(pairs):
        raise ValueError('use each supported native launch option once, with all required options')
    if any(value.startswith('--') for value in options.values()):
        raise ValueError('native launch option values cannot be flags')
    return options


def bind(spec, record, root):
    fields = {'run_id', 'attempt_id', 'host', 'container', 'cwd', 'argv', 'work_root', 'evidence'}
    if not isinstance(spec, dict) or set(spec) != fields:
        raise ValueError('launch spec must freeze run, attempt, host, container, cwd, argv, work root and evidence')
    for key in ('run_id', 'attempt_id', 'host'):
        if not isinstance(spec[key], str) or not RUN_ID.fullmatch(spec[key]) or spec[key] == 'auto':
            raise ValueError(f'{key} must be one explicit identifier')
    journal = record['spec']
    if spec['run_id'] != journal['run_id'] or spec['host'] != journal['scope'].get('host'):
        raise ValueError('launch run and explicit single Host must match the journal')
    if 'hosts' in journal['scope'] and journal['scope']['hosts'] != [spec['host']]:
        raise ValueError('multi-host launch registration is not supported')
    cwd, work_root = map(canonical_path, (spec['cwd'], spec['work_root']))
    if cwd != root or work_root == Path('/') or not work_root.is_dir():
        raise ValueError('launch requires this checkout as cwd and an existing bounded work root')
    argv = spec['argv']
    capability = journal['capability_id']
    options = native_options(argv, cwd, capability, journal['selection'])
    input_flags = options.keys() - {'--role', '--run-id', '--output-dir', '--scope', '--client-probe-timeout'}
    frozen = {}
    for flag in sorted(input_flags):
        path = str(canonical_path(options[flag]))
        if path not in record['context']:
            raise ValueError(f'freeze native launch input {flag} in the journal first')
        frozen[flag] = {'path': path, 'sha256': record['context'][path]}
    manifest = frozen['--service-manifest']['path']
    if manifest not in {str(Path(check['manifest']).resolve()) for check in journal['before']}:
        raise ValueError('launch service manifest must match a native journal preflight gate')
    service = json.loads(Path(manifest).read_text())
    if (spec['container'] != service.get('optimization_container_name') or
            not isinstance(spec['container'], str) or not spec['container'].strip()):
        raise ValueError('launch container must match the frozen service manifest')
    if service.get('host') != spec['host']:
        raise ValueError('launch Host must match the frozen service manifest')

    raw_evidence = spec['evidence']
    evidence_keys = {'client_log', 'native_root', 'process_observation'}
    if not isinstance(raw_evidence, dict) or set(raw_evidence) != evidence_keys:
        raise ValueError('record exact native root, client log and process observation locations')
    evidence = {key: canonical_path(raw_evidence[key]) for key in evidence_keys}
    if (len(set(evidence.values())) != len(evidence) or any(
            path == work_root or not path.is_relative_to(work_root) for path in evidence.values())):
        raise ValueError('distinct native evidence paths must be within the work root')
    if any(str(path) in record['context'] for path in evidence.values()):
        raise ValueError('native evidence paths must not overwrite frozen inputs')
    if capability == 'e2e/performance':
        if options['--run-id'] != spec['run_id']:
            raise ValueError('native benchmark --run-id must match the journal')
        if options['--role'] not in ('baseline', 'candidate', 'revert'):
            raise ValueError('invalid native benchmark role')
        native_root = canonical_path(options['--output-dir']) / spec['run_id']
    else:
        config = json.loads(Path(frozen['--config']['path']).read_text())
        native_root = canonical_path(config.get('output_root'))
    if native_root != evidence['native_root']:
        raise ValueError('native output root does not match the recorded observation location')
    if any(evidence[key].is_relative_to(native_root) for key in ('client_log', 'process_observation')):
        raise ValueError('keep launch observations outside the runner-created native output root')
    if capability == 'e2e/performance':
        evidence['run_record'] = native_root / 'run-record.json'
        plan = frozen['--config']['path']
        for check in journal['after']:
            if (check['kind'] in ('performance-run', 'performance')
                    and evidence['run_record'] in {Path(p).resolve() for p in check['records']}):
                contract = frozen.get('--comparison-contract', {}).get('path')
                if (plan == str(Path(check['plan']).resolve())
                        and contract == str(Path(check['contract']).resolve())
                        and manifest in {str(Path(p).resolve()) for p in check['services']}):
                    break
        else:
            raise ValueError('native benchmark output, plan, contract and service must match a journal gate')
    return {'run_id': spec['run_id'], 'attempt_id': spec['attempt_id'],
            'host': spec['host'], 'container': spec['container'], 'cwd': str(cwd),
            'work_root': str(work_root), 'argv_sha256': digest(argv), 'inputs': frozen,
            'evidence': {key: str(path) for key, path in evidence.items()}}


def require_unused_locations(binding, capability):
    evidence = binding['evidence']
    target = Path(evidence['native_root'])
    if target.exists() and (capability == 'e2e/performance' or not target.is_dir() or any(target.iterdir())):
        raise ValueError('native output already exists; reconcile the original execution')
    if any(Path(evidence[key]).exists() for key in ('client_log', 'process_observation')):
        raise ValueError('launch evidence already exists; reconcile the original execution')


def unique_fields(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('duplicate field in launch spec')
        value[key] = item
    return value


def launch_spec(path):
    with canonical_path(str(path)).open(encoding='utf-8') as stream:
        return json.load(stream, object_pairs_hook=unique_fields)


def summarize(path, record, receipt, outcome):
    return {'status': 'incomplete', 'execution_state': 'unknown', 'outcome': outcome,
            'journal_state': record['state'], 'journal': str(path),
            'registered_at': receipt['registered_at'], 'binding_sha256': receipt['binding_sha256'],
            **{key: receipt['binding'][key] for key in ('run_id', 'attempt_id', 'evidence')},
            'next_action': ('Invoke the separately approved native command once, then verify native evidence.'
                            if outcome == 'created' else 'Inspect original process and native evidence before considering another run.')}


def register_launch(run_dir, spec):
    directory = canonical_path(str(run_dir))
    path = directory / 'run.json'
    if directory.is_relative_to(agent_step.ROOT / 'models'):
        raise ValueError('launch registrations belong in the approved control directory, outside models/')
    with agent_step.locked(directory):
        record = agent_step.read(path)
        if Path(record['run_dir']) != directory:
            raise ValueError('journal identity differs from the original run directory')
        binding = bind(spec, record, agent_step.ROOT)
        receipt = record.get('launch')
        if receipt is not None:
            verify_receipt(receipt, record)
            if receipt['binding'] != binding:
                raise ValueError('run already has a different launch binding; inspect launch status')
            return summarize(path, record, receipt, 'existing')
        status = agent_step.decision(record)
        if record['state'] != 'ready' or not status['automation_allowed']:
            raise ValueError('a new launch requires a ready run with automation allowed; inspect original evidence')
        agent_step.checks(record['spec'], 'before')
        agent_step.verify_context(record)
        require_unused_locations(binding, record['spec']['capability_id'])
        receipt = {'binding': binding, 'binding_sha256': digest(binding),
                   'registered_at': datetime.now(timezone.utc).isoformat()}
        record['launch'] = receipt
        agent_step.write(path, record)
        # Existing journal writes atomically replace the original. Flush the
        # registration before acknowledging it to the designated launcher.
        with path.open('rb') as stream:
            os.fsync(stream.fileno())
        directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return summarize(path, record, receipt, 'created')


def verify_receipt(receipt, record):
    if (receipt['binding_sha256'] != digest(receipt['binding'])
            or receipt['binding']['run_id'] != record['spec']['run_id']):
        raise ValueError('launch binding content or journal identity changed')


def launch_status(run_dir, attempt_id, spec=None):
    directory = canonical_path(str(run_dir))
    path = directory / 'run.json'
    with agent_step.locked(directory):
        record = agent_step.read(path)
        if Path(record['run_dir']) != directory:
            raise ValueError('journal identity differs from the original run directory')
        receipt = record.get('launch')
        if receipt is None or receipt['binding']['attempt_id'] != attempt_id:
            raise ValueError('attempt not registered in this journal; native execution is unknown')
        verify_receipt(receipt, record)
        if spec is not None:
            if bind(spec, record, agent_step.ROOT) != receipt['binding']:
                raise ValueError('launch spec no longer matches the original receipt')
            for ref in receipt['binding']['inputs'].values():
                if agent_step.sha(ref['path']) != ref['sha256']:
                    raise ValueError('frozen launch input changed; inspect original native evidence')
        return summarize(path, record, receipt, 'observed')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='operation', required=True)
    register = modes.add_parser('register')
    register.add_argument('--spec', type=Path, required=True)
    status = modes.add_parser('status')
    status.add_argument('--attempt-id', required=True)
    status.add_argument('--spec', type=Path, help='optionally verify the original command and current launch input hashes')
    for mode in (register, status):
        mode.add_argument('--run-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        spec = launch_spec(args.spec) if args.spec else None
        if args.operation == 'register':
            result = register_launch(args.run_dir, spec)
        else:
            result = launch_status(args.run_dir, args.attempt_id, spec)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return 0
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({'status': 'incomplete', 'execution_state': 'unknown', 'reason': str(exc)},
                         ensure_ascii=False), flush=True)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
