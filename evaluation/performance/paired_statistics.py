#!/usr/bin/env python3
"""Describe validated performance evidence; optional predeclared process pairs, never a gate."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path


def validate_design(document):
    required = {'schema_version', 'kind', 'independence_basis', 'pairs'}
    if not isinstance(document, dict) or set(document) != required:
        raise ValueError('paired design: missing or unknown fields')
    if type(document['schema_version']) is not int or document['schema_version'] != 1 or document['kind'] != 'paired_process_design':
        raise ValueError('unsupported paired design')
    if not isinstance(document['independence_basis'], str) or not document['independence_basis'].strip():
        raise ValueError('declare the independence basis; timestamps alone do not establish independence')
    pairs = document['pairs']
    if not isinstance(pairs, list) or not 1 <= len(pairs) <= 1000:
        raise ValueError('declare 1–1000 process pairs')
    seen, pair_ids = set(), set()
    for i, pair in enumerate(pairs):
        if not isinstance(pair, dict) or set(pair) != {'id', 'order', 'baseline', 'candidate'}:
            raise ValueError('each pair requires id, order, baseline and candidate run IDs')
        for key in ('id', 'baseline', 'candidate'):
            value = pair[key]
            if not isinstance(value, str) or not value or len(value) > 128 or any(not (c.isascii() and (c.isalnum() or c in '_.-')) for c in value):
                raise ValueError('pair/run ID must be a safe nonempty identifier')
        if pair['order'] != ('AB' if i % 2 == 0 else 'BA'):
            raise ValueError('pairs must alternate AB, BA in declared execution order')
        if pair['id'] in pair_ids or pair['baseline'] == pair['candidate'] or seen.intersection((pair['baseline'], pair['candidate'])):
            raise ValueError('duplicate pair or reused run ID')
        pair_ids.add(pair['id'])
        seen.update((pair['baseline'], pair['candidate']))
    return document


def design_role(design, run_id):
    for pair in design['pairs']:
        for role in ('baseline', 'candidate'):
            if pair[role] == run_id:
                return role
    return None


def describe_pairs(baseline, candidate, direction, threshold):
    if not baseline or len(baseline) != len(candidate) or direction not in ('higher', 'lower'):
        raise ValueError('paired samples and direction are required')
    if type(threshold) not in (int, float) or not math.isfinite(threshold) or not -1 <= threshold <= 1:
        raise ValueError('invalid frozen relative improvement threshold')
    for value in [*baseline, *candidate]:
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError('ratios require finite positive process medians')
    ratios = [c / b if direction == 'higher' else b / c for b, c in zip(baseline, candidate)]
    if any(not math.isfinite(x) or x <= 0 for x in ratios):
        raise ValueError('speedup overflow or underflow')
    ordered = sorted(ratios)
    n = len(ordered)
    # Invert the two-sided sign test at alpha=.05 using exact binomial masses.
    rank = 0
    for k in range(n // 2):
        tail = Fraction(sum(math.comb(n, j) for j in range(k + 1)), 2 ** n)
        if tail <= Fraction(1, 40):
            rank = k + 1
        else:
            break
    gate = (1 + threshold) if direction == 'higher' else (None if threshold == 1 else 1 / (1 - threshold))
    center = ordered[n // 2] if n % 2 else ordered[n // 2 - 1] + (ordered[n // 2] - ordered[n // 2 - 1]) / 2
    report = {'unit': 'ratio', 'pairs': n, 'ratios': ratios, 'median_speedup': center,
              'confidence': 0.95, 'interval': None, 'achieved_coverage': None,
              'gate_speedup': gate, 'gate_relation': 'insufficient_pairs'}
    if rank:
        low, high = ordered[rank - 1], ordered[-rank]
        coverage = 1 - 2 * Fraction(sum(math.comb(n, j) for j in range(rank)), 2 ** n)
        report.update(interval=[low, high], achieved_coverage=float(coverage), order_statistic_rank=rank,
                      gate_relation='unreachable' if gate is None else 'above' if low > gate else 'below' if high < gate else 'straddles')
    return report


def pair_records(design_ref, records):
    import compare_performance as native
    design = validate_design(native.read_json(native.checked(design_ref)))
    selected = [r for r in records if r['role'] in ('baseline', 'candidate')]
    by_id = {r['run_id']: r for r in selected}
    wanted = {p[role] for p in design['pairs'] for role in ('baseline', 'candidate')}
    if len(by_id) != len(selected) or set(by_id) != wanted:
        raise ValueError('all declared pairs must be present, without extra or duplicate B/C runs')
    instances, previous_end = set(), None
    ordered = []
    for pair in design['pairs']:
        for role in (('baseline', 'candidate') if pair['order'] == 'AB' else ('candidate', 'baseline')):
            record = by_id[pair[role]]
            if record['role'] != role:
                raise ValueError('pair role mismatch')
            plan = native.read_json(native.checked(record['artifacts']['plan']))
            if plan.get('paired_design') != design_ref or record.get('input_artifacts', {}).get('paired_design') != design_ref:
                raise ValueError('pairing was not frozen by the native runner before measurement')
            frozen_ref = record['artifacts'].get('paired_design')
            if not isinstance(frozen_ref, dict) or frozen_ref.get('sha256') != design_ref['sha256']:
                raise ValueError('paired design snapshot missing')
            native.checked(frozen_ref)
            service = native.read_json(native.checked(record['artifacts']['service']))
            instance = service['service_instance_id']
            if instance in instances:
                raise ValueError('service instance reused across independent pairs or arms')
            instances.add(instance)
            window = record.get('execution_window', {})
            start, end = window.get('started_unix_ns'), window.get('finished_unix_ns')
            if type(start) is not int or type(end) is not int or not 0 < start < end:
                raise ValueError('native execution window missing or invalid; no retrospective pairing')
            if previous_end is not None and start < previous_end:
                raise ValueError('execution order differs from the design, overlaps, or clock went backwards')
            previous_end = end
            ordered.append(record['run_id'])
    return design, ordered


def report(contract_path, record_paths):
    import compare_performance as native
    output = {'schema_version': 1, 'kind': 'performance_statistics', 'report_only': True,
              'status': 'incomplete', 'issues': [], 'cases': {},
              'claim_scope': 'conditional descriptive analysis; no accuracy/performance acceptance or population P99 claim'}
    comparison = native.compare(contract_path, record_paths)
    output['native_comparison'] = comparison
    if comparison['status'] == 'incomplete':
        output['issues'] = comparison['issues']
        return output
    try:
        records = [native.read_json(native.checked(ref)) for ref in comparison['runs']]
        contract = native.validate_contract(native.read_json(native.checked(comparison['contract'])))
        baseline_plan = native.read_json(native.checked(records[0]['artifacts']['plan']))
        design_ref = baseline_plan.get('paired_design')
        design = order = None
        if design_ref:
            design, order = pair_records(design_ref, records)
            output.update(paired_design=design_ref, execution_order=order, independence_basis=design['independence_basis'],
                          assumptions='independent process pairs from a continuous distribution; declared resource isolation requires review')
        roles = {role: [r for r in records if r['role'] == role] for role in native.ROLES}
        for case_id, case in comparison['cases'].items():
            values = {}
            for spec in [contract['primary'], *contract['guardrails']]:
                metric = spec['metric']
                evidence = case['metrics'].get(metric)
                if evidence is None:
                    raise ValueError('metric unavailable for ratios')
                detail = {'relative_improvement': evidence['relative_improvement'],
                          'process_values': {role: evidence[role]['process_values'] for role in native.ROLES},
                          'pairing': 'not_predeclared', 'interval': None}
                if design:
                    lookup = {r['run_id']: value for role in native.ROLES
                              for r, value in zip(roles[role], evidence[role]['process_values'])}
                    base = [lookup[p['baseline']] for p in design['pairs']]
                    candidate = [lookup[p['candidate']] for p in design['pairs']]
                    threshold = spec.get('min_improvement', -spec.get('max_regression', 0))
                    detail.update(pairing='predeclared_process_pairs',
                                  paired=describe_pairs(base, candidate, spec['direction'], threshold))
                values[metric] = detail
            output['cases'][case_id] = values
        # Recheck all raw evidence after projection, including failed-comparison inputs.
        final_comparison = native.compare(contract_path, record_paths)
        if final_comparison != comparison:
            raise ValueError('native evidence changed during report generation')
        if design_ref:
            native.checked(design_ref)
        output['status'] = 'described_paired' if design else 'described_unpaired'
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
        output.update(status='incomplete', cases={}, issues=[str(exc)])
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contract', type=Path, required=True)
    parser.add_argument('--run-record', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = report(args.contract, args.run_record)
    with args.output.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')
    print(f"{result['status']}: {args.output}")
    raise SystemExit(2 if result['status'] == 'incomplete' else 0)


if __name__ == '__main__':
    main()
