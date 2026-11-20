#!/usr/bin/env python3
"""Read bounded journal status or native progress; delegate updates to agent_step."""
import argparse
import base64
import csv
import json
import os
from pathlib import Path
import re
import stat

import agent_step


MAX_STATUS_BYTES = 4096
MAX_LOG_BYTES = 8192


def short_text(value, limit=160):
    if not isinstance(value, str):
        return None
    encoded = value.encode('utf-8', errors='replace')
    if len(encoded) <= limit:
        return encoded.decode('utf-8')
    return encoded[:limit - 3].decode('utf-8', errors='ignore') + '…'


def short_number(value):
    if type(value) in (int, float) and -2**63 <= value < 2**63:
        return value
    return None


def short_status(result):
    """Keep decision fields while leaving large details in the original journal."""
    def event(entries, fields):
        if not entries:
            return []
        return [{key: (short_number(entries[0][key]) if key in ('at', 'completed_units')
                       else short_text(entries[0][key]))
                 for key in fields if key in entries[0]}]

    summary = {
        'status': result['status'],
        'state': short_text(result['state']),
        'completed_units': short_number(result['completed_units']),
        'automation_allowed': result['automation_allowed'],
        'run_id': short_text(result['run_id']),
        'scope': {key: short_text(result['scope'][key]) for key in ('model', 'host', 'case_id', 'baseline_id')
                  if isinstance(result['scope'].get(key), str)},
        'review_reasons': [short_text(reason, 240) for reason in result['review_reasons']],
        'last_observation': event(result['last_observation'],
                                  ('at', 'completed_units', 'evidence', 'sha256', 'error_signature', 'note')),
        'control_owner': short_text(result['control_owner']),
        'last_intervention': event(result['last_intervention'], ('operation', 'actor', 'at', 'note')),
        'next_action': result['next_action'],
        'detail': 'run.json or --full',
    }
    encoded = compact_json(summary)
    if len(encoded.encode('utf-8')) + 1 <= MAX_STATUS_BYTES:
        return encoded
    # JSON escaping or legacy free-form fields can otherwise exceed the wire limit.
    summary['scope'] = {}
    summary['last_observation'] = event(result['last_observation'], ('at', 'completed_units', 'sha256'))
    summary['last_intervention'] = event(result['last_intervention'], ('operation', 'at'))
    summary['run_id'] = short_text(result['run_id'], 80)
    summary['control_owner'] = None
    summary['review_reasons'] = ['Review required; see --full'] if result['review_reasons'] else []
    summary['truncated'] = True
    return compact_json(summary)


def compact_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def progress_from_lines(lines, kind):
    for line in reversed(lines):
        if kind == 'accuracy':
            match = re.search(r'\[SCORE\] (?:final: )?completed=(\d+)/(\d+), matched=(\d+), timeouts=(\d+),', line)
            if match:
                return dict(zip(('completed', 'total', 'matched', 'timeouts'), map(int, match.groups())))
        elif kind == 'profiling':
            row = next(csv.reader([line]))
            if len(row) >= 6 and all(value.isdecimal() for value in row[:4]):
                match = re.fullmatch(r'(warmup|measured)-(\d+)-profile=(True|False)', row[4])
                if match:
                    return {'case': list(map(int, row[:4])), 'phase': match[1], 'round': int(match[2]),
                            'profile_requested': match[3] == 'True',
                            'successful_requests': int(row[5]) if row[5].isdecimal() else None}
    return None


def log_page(path, offset, limit, kind='text'):
    """Read one byte page from the requested native log without scanning it."""
    if not path.is_absolute() or not 1 <= limit <= MAX_LOG_BYTES or (offset is not None and offset < 0):
        raise ValueError(f'log requires an absolute path, nonnegative offset and 1–{MAX_LOG_BYTES} bytes')
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('log must be a regular file')
        start = max(0, info.st_size - limit) if offset is None else offset
        if start > info.st_size:
            raise ValueError('offset is beyond current log size; inspect rotation or truncation')
        stream.seek(max(0, start - 1))
        begins_line = start == 0 or stream.read(1) == b'\n'
        stream.seek(start)
        page = stream.read(min(limit, info.st_size - start))
    end = start + len(page)
    content = page.decode('utf-8', errors='replace')
    result = {'status': 'observed', 'path': str(path), 'offset': start, 'next_offset': end,
              'size_at_open': info.st_size, 'device': info.st_dev, 'inode': info.st_ino,
              'has_previous': start > 0, 'has_more_at_open': end < info.st_size}
    if kind == 'bytes':
        result['base64'] = base64.b64encode(page).decode('ascii')
    elif kind == 'text':
        result['text'] = content
    else:
        lines = content.split('\n')[0 if begins_line else 1:-1]
        result['progress'] = progress_from_lines(lines, kind)
    return result


def benchmark_progress(path):
    """Read one completed performance_plan round validation when available."""
    match = re.fullmatch(r'([A-Za-z0-9_.-]+)-r([1-9]\d*)\.validation\.json', path.name)
    if not match or not path.is_absolute():
        raise ValueError('benchmark progress requires an absolute <case>-r<round>.validation.json path')
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('round validation must be a regular file')
        data = stream.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024:
        raise ValueError('round validation exceeds 1 MiB; inspect the original artifact')
    value = json.loads(data)
    if (not isinstance(value, dict) or type(value.get('valid')) is not bool or 'returncode' not in value
            or value['returncode'] is not None and type(value['returncode']) is not int
            or not isinstance(value.get('output'), dict)):
        raise ValueError('expected a native performance_plan round validation')
    return {'status': 'observed', 'path': str(path),
            'progress': {'case': match[1], 'round': int(match[2]), 'valid': value['valid'],
                         'returncode': value['returncode']}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    operations = parser.add_subparsers(dest='operation', required=True)
    for operation in ('check', 'observe'):
        mode = operations.add_parser(operation)
        mode.add_argument('--run-dir', required=True, type=Path)
        mode.add_argument('--full', action='store_true', help='emit the original agent_step decision JSON')
        if operation == 'observe':
            mode.add_argument('--evidence', required=True)
            mode.add_argument('--completed', type=int, required=True)
            mode.add_argument('--error-signature')
            mode.add_argument('--note')
    log = operations.add_parser('log')
    log.add_argument('--path', type=Path, required=True, help='absolute approved native artifact path')
    log.add_argument('--offset', type=int, help='first byte; default shows the tail')
    log.add_argument('--limit', type=int, default=None,
                     help=f'log page bytes (default 1024, max {MAX_LOG_BYTES})')
    log.add_argument('--format', choices=('text', 'bytes', 'accuracy', 'profiling', 'benchmark'), default='text',
                     help='text preview, lossless Base64 page or structured interim progress')
    args = parser.parse_args(argv)
    try:
        if args.operation == 'log':
            if args.format == 'benchmark':
                if args.offset is not None or args.limit is not None:
                    raise ValueError('benchmark selects one whole round validation; use bytes for byte pages')
                result = benchmark_progress(args.path)
            else:
                result = log_page(args.path, args.offset, 1024 if args.limit is None else args.limit, args.format)
            print(compact_json(result))
            return 0
        if args.operation == 'observe':
            result = agent_step.update(args.run_dir, 'observe', evidence=args.evidence,
                                       completed=args.completed, error=args.error_signature, note=args.note)
        else:
            result = agent_step.update(args.run_dir, 'check')
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.full else short_status(result))
        return 2 if result['review_reasons'] else 0
    except Exception as exc:
        full = getattr(args, 'full', False)
        failure = {'status': 'incomplete', 'reason': str(exc) if full else short_text(str(exc), 240)}
        print(json.dumps(failure, ensure_ascii=False) if full else compact_json(failure))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
