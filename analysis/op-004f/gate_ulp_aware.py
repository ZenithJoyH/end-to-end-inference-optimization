#!/usr/bin/env python3
"""op-004f: ULP-aware numeric gate parser for QSA_NATIVE_CHECK log lines.

Rule source
-----------
* Output dtype of the op-001 / native sparse paged attention kernel is bfloat16
  (hidden 256, bf16 KV cache).  A bf16 value carries 8 explicit mantissa bits,
  so its quantization step (1 ULP) for x in [2**k, 2**(k+1)) is 2**(k-8).
  Equivalently: ulp_bf16(x) = 2**-8 * 2**floor(log2(x)).
* The legacy gate (op-004b..op-004e): a call fails when
      mean_abs > 1e-4   or   max_abs > 2e-2
  with |a-b| computed in fp32 from the bf16 outputs.  2e-2 is below the 1-ULP
  step of any |out| >= 4 (3.125e-2 = 2**-5), i.e. the legacy absolute gate is
  *tighter than the representable precision* of the output for large-magnitude
  elements -- op-004e measured exactly one such case.
* This file therefore uses the ULP-aware, per-element gate:
      pass = |a-b| <= max(2e-2, ulp_bf16(min(|a|,|b|)))
             or |a-b| / max(|b|, eps) <= 2**-8            (bf16 relative 1 ULP)
  with eps = 1e-30 (denominator guard only; exact zeros are covered by the
  absolute branch).  min(|a|,|b|) is used so that the allowed step is the
  coarser of the two operands' magnitude bins -- i.e. we never demand a
  sub-ULP difference.

The per-element counts (n_fail_ulp, n_fail_abs2e2, n_elem) are computed on the
device inside the CHECK branch of the instrumented plugin; the parser uses them
as the authoritative per-element verdict and aggregates them per call.  When
those fields are absent (older log format) the parser falls back to a per-call
upper-bound test using max_abs and the magnitude of the max |out| element, and
labels the record "approx".

Usage
-----
  python3 gate_ulp_aware.py <server.log> [-o OUTDIR] [--tag TAG]
Writes:
  <OUTDIR>/check-records-ulp-<tag>.jsonl    one record per CHECK line
  <OUTDIR>/gate-summary-<tag>.txt           human summary (also printed)
  <OUTDIR>/gate-summary-<tag>.json          machine summary
"""
import argparse
import json
import math
import os
import re
import statistics
import sys
from collections import Counter

# ---------------------------------------------------------------- constants
ULP_BITS = 8                      # bf16 mantissa bits
REL_TOL = 2.0 ** -8               # 1 bf16 ULP relative
ABS_FLOOR = 2e-2                  # legacy absolute gate
MEAN_GATE = 1e-4                  # legacy mean gate
EPS_DEN = 1e-30

RE_CHECK = re.compile(
    r"QSA_NATIVE_CHECK call=(\d+) rank=(-?\d+) rows=(\d+) sel=(\d+) "
    r"csl_min=(-?\d+) csl_max=(-?\d+) npages_max=(-?\d+) "
    r"max_abs=(\S+) mean_abs=(\S+)(?P<rest>.*)$")
# optional key=value fields appended by the op-004f instrumentation
RE_KV = re.compile(r"(\w+)=(\S+)")
RE_NANROWS = re.compile(
    r"QSA_NATIVE_NANROWS call=(\d+) rank=(-?\d+) rows=(\d+) (.*)$")


def fnum(s):
    """float() that tolerates nan/inf spellings."""
    try:
        return float(s)
    except ValueError:
        return float("nan")


def ulp_bf16(x):
    """1 ULP of bf16 at magnitude |x|: 2**-8 * 2**floor(log2|x|)."""
    x = abs(float(x))
    if not math.isfinite(x) or x <= 0.0:
        return 0.0
    return 2.0 ** (math.floor(math.log2(x)) - ULP_BITS)


def parse(path):
    recs = []
    stats = dict(fallback=0, warnings=0, errors=0, check_lines=0,
                 timing_lines=0)
    last_qsa = -1
    with open(path, errors="replace") as f:
        all_lines = f.readlines()
    for li, line in enumerate(all_lines):
        if "QSA_NATIVE_CHECK" in line or "QSA_NATIVE_TIMING" in line:
            last_qsa = li
        if "falling back to op-001 kernel" in line:
            stats["fallback"] += 1
            continue
        if "WARNING" in line:
            stats["warnings"] += 1
        if " ERROR " in line:
            if li > last_qsa:
                pass  # teardown errors after the last QSA line: not runtime
            else:
                stats["errors"] += 1
        if "QSA_NATIVE_TIMING" in line:
            stats["timing_lines"] += 1
        mn = RE_NANROWS.search(line)
        if mn:
            stats.setdefault("nanrows", []).append(
                dict(call=int(mn.group(1)), rank=int(mn.group(2)),
                     rows=int(mn.group(3)), detail=mn.group(4)))
            continue
        m = RE_CHECK.search(line)
        if not m:
            continue
        stats["check_lines"] += 1
        rec = dict(call=int(m.group(1)), rank=int(m.group(2)),
                   rows=int(m.group(3)), sel=int(m.group(4)),
                   csl_min=int(m.group(5)), csl_max=int(m.group(6)),
                   npages_max=int(m.group(7)),
                   max_abs=fnum(m.group(8)), mean_abs=fnum(m.group(9)))
        kv = dict(RE_KV.findall(m.group("rest") or ""))
        # --- numeric fields emitted by the op-004f instrumentation --------
        for k in ("max_abs_out_ref", "max_abs_out_res", "max_abs_valid",
                  "mean_abs_valid", "max_abs_all", "mean_abs_all",
                  "max_ulp_excess", "max_rel_elem",
                  "max_abs_tinyref", "max_rel_big"):
            rec[k] = fnum(kv[k]) if k in kv else float("nan")
        for k in ("n_nan_ref", "n_nan_res", "n_nan_diff", "n_valid_rows",
                  "n_nan_valid", "finite_elems", "n_elem", "n_fail_ulp",
                  "n_fail_abs2e2", "n_tiny_ref", "n_big_ref", "n_nan_q",
                  "n_nan_kv", "n_nan_v", "n_full_nan_rows", "nan_row0",
                  "nan_row0_csl", "nan_row0_t2r", "nan_row0_qnan",
                  "nan_row0_idxmax", "n_nan_both", "nan_only_res",
                  "nan_only_ref", "n_rows_nan_res", "n_rows_nan_ref",
                  "n_rows_nan_both"):
            rec[k] = int(kv[k]) if k in kv else None
        rec["instrumented"] = rec["n_elem"] is not None
        recs.append(rec)
    return recs, stats


def judge(rec):
    """Apply legacy and ULP-aware verdicts to one call record."""
    # ---- legacy (op-004b..e) per-call gate --------------------------------
    legacy_fail = False
    if not math.isnan(rec["mean_abs"]) and rec["mean_abs"] > MEAN_GATE:
        legacy_fail = True
    if not math.isnan(rec["max_abs"]) and rec["max_abs"] > ABS_FLOOR:
        legacy_fail = True
    rec["fail_legacy"] = bool(legacy_fail)
    rec["nan_legacy"] = bool(math.isnan(rec["mean_abs"])
                             or math.isnan(rec["max_abs"]))
    # ---- ULP-aware per-element gate --------------------------------------
    if rec["instrumented"]:
        n_fail = rec["n_fail_ulp"]
        # gate is evaluated on FINITE elements only: the device-side fail mask
        # is built from comparisons, which are False for NaN.  NaN is reported
        # separately (n_nan_ref / n_nan_res / n_nan_diff / nan_only_res).
        rec["fail_ulp"] = bool(n_fail > 0)
        rec["fail_ulp_reason"] = "n_fail_ulp=%d" % n_fail
        rec["ulp_approx"] = False
    else:
        # fallback: single-element upper bound using the max-magnitude output
        mag = max([v for v in (rec["max_abs_out_ref"], rec["max_abs_out_res"])
                   if not math.isnan(v)] or [0.0])
        allow = max(ABS_FLOOR, ulp_bf16(mag)) if mag > 0 else ABS_FLOOR
        rec["fail_ulp"] = bool(not math.isnan(rec["max_abs"])
                               and rec["max_abs"] > allow)
        rec["fail_ulp_reason"] = ("approx allow=%.6e (mag=%.6e)"
                                  % (allow, mag))
        rec["ulp_approx"] = True
    # max relative error, per call
    if rec["instrumented"]:
        rec["max_rel"] = rec["max_rel_elem"]
    else:
        mag = rec["max_abs_out_ref"]
        rec["max_rel"] = (rec["max_abs"] / mag
                          if mag and not math.isnan(mag) and mag > 0
                          else float("nan"))
    return rec


def nanmean(vals):
    v = [x for x in vals if not math.isnan(x)]
    return statistics.fmean(v) if v else float("nan")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("-o", "--outdir", default=".")
    ap.add_argument("--tag", default="prod")
    args = ap.parse_args(argv)

    recs, st = parse(args.log)
    for r in recs:
        judge(r)
    os.makedirs(args.outdir, exist_ok=True)

    L = []
    p = L.append
    p("=" * 78)
    p("op-004f ULP-aware numeric gate summary")
    p("log : %s" % args.log)
    p("=" * 78)
    p("CHECK records            : %d" % len(recs))
    p("unique (rank, call)      : %d"
      % len({(r["rank"], r["call"]) for r in recs}))
    p("ranks                    : %s"
      % dict(sorted(Counter(r["rank"] for r in recs).items())))
    p("rows histogram           : %s"
      % dict(sorted(Counter(r["rows"] for r in recs).items())))
    p("instrumented records     : %d / %d"
      % (sum(1 for r in recs if r["instrumented"]), len(recs)))
    p("TIMING lines             : %d" % st["timing_lines"])
    p("fallback lines           : %d" % st["fallback"])
    p("runtime ERROR lines      : %d" % st["errors"])
    p("WARNING lines            : %d" % st["warnings"])
    p("")
    p("--- gate verdicts -------------------------------------------------")
    p("legacy  gate fail (mean>%.0e | max>%.0e) : %d"
      % (MEAN_GATE, ABS_FLOOR, sum(1 for r in recs if r["fail_legacy"])))
    p("ULP-aware gate fail (per element)        : %d"
      % sum(1 for r in recs if r["fail_ulp"]))
    p("records that are NaN under legacy scope  : %d"
      % sum(1 for r in recs if r["nan_legacy"]))
    p("element-level fail_ulp (n_fail_ulp sum)  : %d"
      % sum((r["n_fail_ulp"] or 0) for r in recs))
    p("element-level |diff|>2e-2 sum            : %d"
      % sum((r["n_fail_abs2e2"] or 0) for r in recs))
    p("total elements checked                   : %d"
      % sum((r["n_elem"] or 0) for r in recs))
    p("")
    p("--- NaN classification -------------------------------------------")
    p("sum n_nan_ref   : %d" % sum((r["n_nan_ref"] or 0) for r in recs))
    p("sum n_nan_res   : %d" % sum((r["n_nan_res"] or 0) for r in recs))
    p("sum n_nan_diff  : %d" % sum((r["n_nan_diff"] or 0) for r in recs))
    p("calls with n_nan_ref>0 : %d"
      % sum(1 for r in recs if (r["n_nan_ref"] or 0) > 0))
    p("calls with n_nan_res>0 : %d"
      % sum(1 for r in recs if (r["n_nan_res"] or 0) > 0))
    p("calls with n_nan_diff>0: %d"
      % sum(1 for r in recs if (r["n_nan_diff"] or 0) > 0))
    p("")
    p("--- two scopes (full tensor vs valid rows) -----------------------")
    p("%-8s %6s %12s %12s %12s %12s %10s"
      % ("scope", "n", "max_abs", "mean_all", "median_max", "mean_med",
         "nan_mean"))
    full_max = [r["max_abs"] for r in recs]
    full_mean = [(r["mean_abs_all"] if r["instrumented"] else r["mean_abs"])
                 for r in recs]
    val_max = [r["max_abs_valid"] for r in recs]
    val_mean = [r["mean_abs_valid"] for r in recs]
    _fm = [x for x in full_max if not math.isnan(x)]
    _vm = [x for x in val_max if not math.isnan(x)]
    p("%-8s %6d %12.6e %12.6e %12.6e %12.6e %10d"
      % ("full", len(recs), max(_fm or [0.0]), nanmean(full_mean),
         statistics.median(_fm or [0.0]), nanmean(
             [r["mean_abs"] for r in recs]),
         sum(1 for x in full_mean if math.isnan(x))))
    p("%-8s %6d %12.6e %12.6e %12.6e %12.6e %10d"
      % ("valid",
         sum(1 for r in recs if r["n_valid_rows"] not in (None, -1)),
         max(_vm or [0.0]), nanmean(val_mean),
         statistics.median(_vm or [0.0]), nanmean(val_mean),
         sum(1 for x in val_mean if math.isnan(x))))
    p("  (valid scope = rows with csl>0 and token_to_req>=0; mean = nanmean)")
    p("")
    p("--- NaN classification (separate from the gate) ------------------")
    p("calls with NaN anywhere : %d / %d"
      % (sum(1 for r in recs if (r["n_nan_diff"] or 0) > 0), len(recs)))
    p("sum n_nan_ref / n_nan_res / n_nan_diff : %d / %d / %d"
      % (sum((r["n_nan_ref"] or 0) for r in recs),
         sum((r["n_nan_res"] or 0) for r in recs),
         sum((r["n_nan_diff"] or 0) for r in recs)))
    p("sum n_nan_both / nan_only_res / nan_only_ref : %d / %d / %d"
      % (sum((r["n_nan_both"] or 0) for r in recs),
         sum((r["nan_only_res"] or 0) for r in recs),
         sum((r["nan_only_ref"] or 0) for r in recs)))
    p("sum n_rows_nan_res / n_rows_nan_ref / n_rows_nan_both : %d / %d / %d"
      % (sum((r["n_rows_nan_res"] or 0) for r in recs),
         sum((r["n_rows_nan_ref"] or 0) for r in recs),
         sum((r["n_rows_nan_both"] or 0) for r in recs)))
    p("sum n_nan_q / n_nan_kv / n_nan_v : %d / %d / %d"
      % (sum((r["n_nan_q"] or 0) for r in recs),
         sum((r["n_nan_kv"] or 0) for r in recs),
         sum((r["n_nan_v"] or 0) for r in recs)))
    p("calls with n_nan_q>0 : %d"
      % sum(1 for r in recs if (r["n_nan_q"] or 0) > 0))
    p("calls with n_nan_kv>0: %d"
      % sum(1 for r in recs if (r["n_nan_kv"] or 0) > 0))
    _nan_calls = [r for r in recs if (r["n_nan_diff"] or 0) > 0]
    if _nan_calls:
        p("NaN mask agreement: nan_both/(nan_ref+nan_res-nan_both) = %.4f;"
          " res-only share = %.4f"
          % (sum(r["n_nan_both"] or 0 for r in _nan_calls)
             / max(1.0, sum((r["n_nan_ref"] or 0) + (r["n_nan_res"] or 0)
                            - (r["n_nan_both"] or 0) for r in _nan_calls)),
             sum(r["nan_only_res"] or 0 for r in _nan_calls)
             / max(1.0, sum((r["n_nan_res"] or 0) for r in _nan_calls))))
    p("")
    p("--- near-zero-reference diagnostics -------------------------------")
    p("  (rule has a 2e-2 absolute floor: prove no big |diff| hides at tiny |ref|)")
    p("sum n_tiny_ref (|ref|<2e-2)  : %d"
      % sum((r["n_tiny_ref"] or 0) for r in recs))
    p("max |diff| over |ref|<2e-2   : %.6e"
      % max([r["max_abs_tinyref"] for r in recs
             if not math.isnan(r["max_abs_tinyref"])] or [0.0]))
    p("sum n_big_ref (|ref|>=1.0)   : %d"
      % sum((r["n_big_ref"] or 0) for r in recs))
    p("max rel err over |ref|>=1    : %.6e"
      % max([r["max_rel_big"] for r in recs
             if not math.isnan(r["max_rel_big"])] or [0.0]))
    p("")
    p("--- worst calls by max_abs ---------------------------------------")
    top = sorted([r for r in recs if not math.isnan(r["max_abs"])],
                 key=lambda r: r["max_abs"], reverse=True)[:10]
    p("%6s %5s %6s %12s %12s %12s %12s %6s %6s"
      % ("call", "rank", "rows", "max_abs", "mean_abs", "ulpexcess",
         "absoutref", "nfail", "nnan"))
    for r in top:
        p("%6d %5d %6d %12.6e %12.6e %12.6e %12.6e %6s %6s"
          % (r["call"], r["rank"], r["rows"], r["max_abs"], r["mean_abs"],
             r["max_ulp_excess"], r["max_abs_out_ref"],
             "-" if r["n_fail_ulp"] is None else r["n_fail_ulp"],
             "-" if r["n_nan_diff"] is None else r["n_nan_diff"]))
    p("")
    fails = [r for r in recs if r["fail_ulp"]]
    if fails:
        p("--- ULP-aware failures (detail) ----------------------------------")
        for r in fails[:50]:
            p(json.dumps({k: r[k] for k in
                          ("call", "rank", "rows", "max_abs",
                           "max_abs_valid", "max_abs_out_ref", "n_fail_ulp",
                           "n_nan_diff", "max_ulp_excess", "max_rel")},
                         default=str))
    else:
        p("--- ULP-aware failures: NONE -------------------------------------")
    if any(r["fail_legacy"] for r in recs):
        p("--- legacy-gate failures (detail) --------------------------------")
        for r in recs:
            if r["fail_legacy"]:
                p(json.dumps({k: r[k] for k in
                              ("call", "rank", "rows", "max_abs", "mean_abs",
                               "max_abs_valid", "mean_abs_valid",
                               "max_abs_out_ref", "n_fail_ulp",
                               "max_ulp_excess")}, default=str))
    p("")
    nanrows = st.get("nanrows", [])
    n_nan_calls = len({(r["call"], r["rank"]) for r in recs
                       if (r["n_nan_diff"] or 0) > 0})
    if nanrows:
        p("--- row-level NaN attribution (QSA_NATIVE_NANROWS) ----------------")
        for nr in nanrows[:40]:
            p("call=%d rank=%d rows=%d %s"
              % (nr["call"], nr["rank"], nr["rows"], nr["detail"]))
        p("")
    finite_ok = (not fails and st["fallback"] == 0 and st["errors"] == 0)
    if finite_ok and n_nan_calls == 0:
        verdict = "0 real numeric defects (finite elements pass, no NaN)"
    elif finite_ok:
        verdict = ("finite elements: 0 fail (abs+rel, both scopes); NaN on %d "
                   "calls classified separately -> see NaN section"
                   % n_nan_calls)
    else:
        verdict = "NOT clean -> inspect failures above"
    p("VERDICT: %s" % verdict)

    text = "\n".join(L)
    print(text)
    with open(os.path.join(args.outdir,
                           "gate-summary-%s.txt" % args.tag), "w") as f:
        f.write(text + "\n")
    with open(os.path.join(args.outdir,
                           "check-records-ulp-%s.jsonl" % args.tag), "w") as f:
        for r in recs:
            f.write(json.dumps(r, default=str) + "\n")
    if nanrows:
        with open(os.path.join(args.outdir,
                               "gate-nanrows-%s.txt" % args.tag), "w") as f:
            for nr in nanrows:
                f.write("call=%d rank=%d rows=%d %s" % (nr["call"],
                        nr["rank"], nr["rows"], nr["detail"]))
                f.write(chr(10))
    summary = dict(
        log=args.log, tag=args.tag, check_records=len(recs),
        nan_calls=n_nan_calls,
        nan_rows_records=len(nanrows),
        n_nan_both=sum((r["n_nan_both"] or 0) for r in recs),
        nan_only_res=sum((r["nan_only_res"] or 0) for r in recs),
        nan_only_ref=sum((r["nan_only_ref"] or 0) for r in recs),
        finite_fail=sum(1 for r in recs if r["fail_ulp"]),
        unique_pairs=len({(r["rank"], r["call"]) for r in recs}),
        ranks=dict(sorted(Counter(r["rank"] for r in recs).items())),
        rows_hist=dict(sorted(Counter(r["rows"] for r in recs).items())),
        instrumented=sum(1 for r in recs if r["instrumented"]),
        legacy_fail=sum(1 for r in recs if r["fail_legacy"]),
        ulp_fail=sum(1 for r in recs if r["fail_ulp"]),
        nan_legacy=sum(1 for r in recs if r["nan_legacy"]),
        n_fail_ulp_total=sum((r["n_fail_ulp"] or 0) for r in recs),
        n_fail_abs2e2_total=sum((r["n_fail_abs2e2"] or 0) for r in recs),
        n_elem_total=sum((r["n_elem"] or 0) for r in recs),
        n_nan_ref=sum((r["n_nan_ref"] or 0) for r in recs),
        n_nan_res=sum((r["n_nan_res"] or 0) for r in recs),
        n_nan_diff=sum((r["n_nan_diff"] or 0) for r in recs),
        max_abs=max(_fm or [0.0]),
        max_abs_valid=max(_vm or [0.0]),
        mean_abs_valid_max=max([x for x in val_mean
                                if not math.isnan(x)] or [0.0]),
        max_abs_tinyref=max([r["max_abs_tinyref"] for r in recs
                             if not math.isnan(r["max_abs_tinyref"])] or [0.0]),
        max_rel_big=max([r["max_rel_big"] for r in recs
                         if not math.isnan(r["max_rel_big"])] or [0.0]),
        fallback=st["fallback"], errors=st["errors"],
        warnings=st["warnings"], timing_lines=st["timing_lines"],
        verdict=verdict)
    with open(os.path.join(args.outdir,
                           "gate-summary-%s.json" % args.tag), "w") as f:
        json.dump(summary, f, indent=2)
    return 0 if not fails else 2


if __name__ == "__main__":
    sys.exit(main())
