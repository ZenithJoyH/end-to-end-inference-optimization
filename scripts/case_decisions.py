#!/usr/bin/env python3
"""Project explicit Markdown case evidence into source-linked decision views; no execution."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CONTEXT_KEYS = {'platform', 'phase', 'shape', 'dtype', 'graph', 'revision', 'operator'}
PATTERNS = {
    'scope': r'环境|路径|形状|shape|revision|匹配|模型/平台|有效.*head|阶段|scope|environment',
    'observation': r'瓶颈|观测|证据|profile|trace|bottleneck|observation',
    'outcome': r'状态|结果|决策|回退|保留|kept|reverted|rejected|not.proven|outcome|failed',
    'next_check': r'首个|首查|先查|先检查|下一|future_first_check|revisit|new_frontier',
    'stop': r'停止|止损|门槛|stop|不合入|淘汰',
    'limits': r'限制|未知|未测|未验证|尚未|不能|不是|不证明|不外推|incomplete|unknown|limits|unproven',
    'reason': r'机制|原因|因为|导致|反例|revised_belief|knowledge_delta|知识差量|reason',
}


def read_source(path, root=ROOT):
    path = Path(path).resolve(strict=True)
    if not path.is_relative_to(root.resolve()) or path.suffix != '.md':
        raise ValueError('select a Markdown source inside this repository')
    raw = path.read_bytes()
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError('source exceeds 2 MiB; select a narrower evidence file')
    return raw.decode('utf-8'), {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest()}


def project(text, source):
    """Keep all bytes of each section as text. Categories never establish semantic facts."""
    lines = text.splitlines()
    starts, fence = [], None
    for i, line in enumerate(lines):
        marker = re.match(r'^\s*(`{3,}|~{3,})', line)
        if marker:
            token = marker[1][0]
            if fence is None:
                fence = token
            elif fence == token:
                fence = None
            continue
        if fence is None and re.match(r'^##\s+\S', line):
            starts.append(i)
    if not starts:
        starts = [0]
    cards = []
    for start, end in zip(starts, [*starts[1:], len(lines)]):
        block = lines[start:end]
        # Tables/navigation are useful sources to read, but not individual case cards.
        if not any(line.strip() and not line.startswith(('#', '|')) for line in block):
            continue
        title = block[0].lstrip('# ').strip() if block else ''
        fragments = {key: [] for key in PATTERNS}
        heading = ''
        # Paragraphs retain wrapped lines; a bullet starts another independently cited fragment.
        chunks, current = [], []
        for offset, line in enumerate(block):
            if not line.strip() or re.match(r'^#{2,}\s|^\s*[-*]\s|^\d+\.\s', line):
                if current:
                    chunks.append(current)
                    current = []
            if line.strip():
                current.append((start + offset + 1, line))
        if current:
            chunks.append(current)
        for chunk in chunks:
            body = '\n'.join(line for _, line in chunk)
            if body.startswith('#'):
                heading = body
            probe = heading + '\n' + body
            fragment = {'start_line': chunk[0][0], 'end_line': chunk[-1][0], 'text': body}
            for key, pattern in PATTERNS.items():
                if re.search(pattern, probe, re.IGNORECASE):
                    fragments[key].append(fragment)
        cards.append({'id': f"{source['path']}:{start + 1}", 'title': title,
                      'source': {**source, 'start_line': start + 1, 'end_line': end},
                      'fragments': fragments, 'text': '\n'.join(block),
                      'missing_fields': [k for k, v in fragments.items() if not v],
                      'applicability': 'requires_review'})
    return cards


def search(sources, query='', context=None, limit=5, root=ROOT):
    if not sources or len(sources) > 40 or not 1 <= limit <= 50:
        raise ValueError('select 1–40 explicit sources and a limit of 1–50')
    context = context or {}
    if set(context) - CONTEXT_KEYS or any(not isinstance(v, str) or not v.strip() for v in context.values()):
        raise ValueError('unsupported context key or empty value')
    tokens = query.casefold().split()
    matches, refs, seen = [], [], set()
    for path in sources:
        body, ref = read_source(path, root)
        if ref['path'] in seen:
            raise ValueError('duplicate source')
        seen.add(ref['path'])
        refs.append(ref)
        for card in project(body, ref):
            hay = (card['title'] + '\n' + card['text']).casefold()
            if not all(token in hay for token in tokens):
                continue
            scope = '\n'.join(f['text'] for f in card['fragments']['scope']).casefold()
            card['context_checks'] = {
                key: {'value': value, 'status': 'mentioned' if value.casefold() in scope else 'unconfirmed'}
                for key, value in context.items()}
            mentions = sum(c['status'] == 'mentioned' for c in card['context_checks'].values())
            score = sum(hay.count(token) for token in tokens)
            card['ranking'] = {'context_mentions': mentions, 'query_occurrences': score}
            matches.append(card)
    matches.sort(key=lambda c: (-c['ranking']['context_mentions'], -c['ranking']['query_occurrences'], c['id']))
    return {'schema_version': 1, 'kind': 'case_decision_projection', 'status': 'matched' if matches else 'no_match',
            'claim_scope': 'historical text navigation only; no compatibility, current dispatch or performance verdict',
            'query': query, 'context': context, 'inputs': refs, 'total_matches': len(matches),
            'cards': matches[:limit]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, action='append', required=True)
    parser.add_argument('--query', default='')
    parser.add_argument('--context', action='append', default=[], metavar='KEY=TEXT')
    parser.add_argument('--limit', type=int, default=5)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        context = {}
        for item in args.context:
            key, value = item.split('=', 1)
            if key in context:
                raise ValueError('duplicate context key')
            context[key] = value
        report = search(args.source, args.query, context, args.limit)
        data = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
        if args.output:
            with args.output.open('x', encoding='utf-8') as handle:
                handle.write(data)
        else:
            print(data, end='')
    except (ValueError, OSError, UnicodeError) as exc:
        parser.exit(2, f'{exc}\n')


if __name__ == '__main__':
    main()
