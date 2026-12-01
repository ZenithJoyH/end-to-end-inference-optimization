#!/usr/bin/env python3
"""Benchmark / load-test client for vLLM pooling (cross-encoder reranker) services.

Targets two vLLM 0.32 pooling/classify endpoints and never uses chat/completions:

  POST /rerank  {"model": str, "query": str, "documents": [str, ...]}
                -> {"results": [{"index": int, "relevance_score": float}, ...]}
  POST /score   {"model": str, "text_1": str, "text_2": str}
                -> {"results": [{"index": 0, "relevance_score": float}]}

The workload uses a fixed English word pool so that query/document token
lengths are reproducible from --seed.  At startup the real tokenizer is
consulted (server POST /tokenize by default, or --tokenizer with a local
tokenizers/tokenizer.json file); generated text is calibrated to the requested
token targets within +/-2 tokens and the measured distribution is written to
the result JSON.

Metrics: successes, failures, requests/s, pairs/s, input tokens/s and
P50/P90/P99/mean/max latency.  Warmup requests are excluded from measurement.
Every configured measurement round is retained; round 1 is never discarded.
HTTP non-200, connection errors, timeouts and invalid response bodies count as
failures and make the process exit non-zero, unless --allow-failure-rate
explicitly permits a non-zero measured failure rate.  A missing/failed round is
never silently treated as success.

The result JSON is written with ensure_ascii=False, indent=2, sort_keys=True
so that it can be hashed reproducibly.  Version fields are empty placeholders
for the caller to fill.

This client only talks HTTP to --base-url; it does not perform SSH/Ansible/
docker operations or service lifecycle management.

Usage:
  python3 benchmarks/rerank_perf.py \\
    --base-url http://127.0.0.1:8000 \\
    --model BAAI/bge-reranker-v2-m3 \\
    --endpoint rerank \\
    --query-tokens 64 --doc-tokens 512 --docs-per-request 8 \\
    --concurrency 32 --num-requests 256 --warmup 8 --rounds 3 \\
    --output-json benchmark_results/rerank.json

Exit codes:
  0  all warmup and measured requests succeeded (or measured failure rate is
     within an explicit --allow-failure-rate) and all rounds were executed
  1  request failures, invalid responses, calibration failure, incomplete
     rounds, or result JSON could not be written
  2  command-line usage error
"""

import argparse
import concurrent.futures
import json
import math
import os
import random
import socket
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

try:  # requests is optional; the standard library path is always available.
    import requests
except ImportError:  # pragma: no cover - exercised by environments without requests
    requests = None


SCHEMA_VERSION = 1
TOKEN_TOLERANCE = 2
CALIBRATION_MAX_ATTEMPTS = 10
MAX_DOC_TOKEN_SAMPLES = 8
MAX_FAILURE_DETAILS = 20
DEFAULT_BASE_URL = "http://127.0.0.1:8000"

# Deliberately boring single-token English words, so that "number of words" is
# a good initial estimate of "number of tokens" for common BPE tokenizers.
WORD_POOL = [
    "the", "of", "and", "to", "in", "a", "is", "that", "for", "it", "as",
    "was", "with", "be", "by", "on", "not", "he", "this", "are", "or", "his",
    "from", "at", "which", "but", "have", "an", "had", "they", "you", "were",
    "their", "one", "all", "we", "can", "her", "has", "there", "been", "if",
    "more", "when", "will", "would", "who", "so", "no", "she", "other", "its",
    "may", "what", "up", "out", "them", "than", "these", "some", "could",
    "time", "people", "into", "only", "new", "also", "any", "first", "because",
    "how", "make", "well", "way", "even", "use", "such", "work", "two", "part",
    "take", "know", "place", "year", "good", "each", "much", "where", "think",
    "help", "through", "before", "right", "still", "find", "here", "thing",
    "many", "give", "over", "after", "again", "most", "then", "same", "our",
    "under", "while", "about", "against", "between", "during", "without",
    "before", "around", "because", "small", "large", "early", "young", "long",
    "public", "later", "local", "social", "national", "possible", "important",
    "service", "system", "result", "report", "request", "document", "query",
]


class ClientError(Exception):
    """A request/response failure that should be counted as a failed request."""

    def __init__(self, kind, message, status_code=None, response_excerpt=""):
        super(ClientError, self).__init__(message)
        self.kind = kind
        self.message = message
        self.status_code = status_code
        self.response_excerpt = response_excerpt or ""


def positive_int(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected an integer, got %r" % text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be >= 1, got %d" % value)
    return value


def non_negative_int(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected an integer, got %r" % text)
    if value < 0:
        raise argparse.ArgumentTypeError("must be >= 0, got %d" % value)
    return value


def positive_float(text):
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a number, got %r" % text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("must be a finite number > 0, got %r" % text)
    return value


def failure_rate(text):
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a float, got %r" % text)
    if not math.isfinite(value) or value < 0 or value > 1:
        raise argparse.ArgumentTypeError("must be within [0, 1], got %r" % text)
    return value


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  # dry-run: parse and print one request body, send nothing\n"
            "  python3 benchmarks/rerank_perf.py --model my-reranker --dry-run\n"
            "\n"
            "  # rerank benchmark, 3 rounds of 256 requests at concurrency 32\n"
            "  python3 benchmarks/rerank_perf.py --base-url http://127.0.0.1:8000 \\\n"
            "      --model BAAI/bge-reranker-v2-m3 --query-tokens 64 \\\n"
            "      --doc-tokens 512 --docs-per-request 8 --concurrency 32 \\\n"
            "      --num-requests 256 --warmup 8 --rounds 3 \\\n"
            "      --output-json benchmark_results/rerank.json\n"
            "\n"
            "Exit codes: 0 success, 1 request/calibration/round/IO failure,\n"
            "2 command-line usage error.  Failures are never silently ignored.\n"
        ),
    )
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL,
                        help="service base URL, e.g. http://127.0.0.1:8000 "
                             "(default: %(default)s)")
    parser.add_argument("--model", required=True,
                        help="model name exposed by the service (required)")
    parser.add_argument("--endpoint", choices=("rerank", "score"), default="rerank",
                        help="pooling API to exercise (default: %(default)s)")
    parser.add_argument("--query-tokens", type=positive_int, default=64,
                        help="target query length in tokens (default: %(default)s)")
    parser.add_argument("--doc-tokens", type=positive_int, default=512,
                        help="target length of every document in tokens "
                             "(default: %(default)s)")
    parser.add_argument("--docs-per-request", type=positive_int, default=8,
                        help="documents per rerank request; must be 1 for "
                             "--endpoint score (default: %(default)s)")
    parser.add_argument("--concurrency", type=positive_int, default=8,
                        help="in-flight HTTP requests (default: %(default)s)")
    parser.add_argument("--num-requests", type=positive_int, default=32,
                        help="measured requests per round (default: %(default)s)")
    parser.add_argument("--rounds", type=positive_int, default=1,
                        help="number of measured rounds, all retained and "
                             "summarized (default: %(default)s)")
    parser.add_argument("--warmup", type=non_negative_int, default=4,
                        help="warmup requests, excluded from measured metrics "
                             "(default: %(default)s)")
    parser.add_argument("--timeout", type=positive_float, default=60.0,
                        help="per-request timeout in seconds (default: %(default)s)")
    parser.add_argument("--seed", type=int, default=42,
                        help="base seed for text generation (default: %(default)s)")
    parser.add_argument("--output-json", default=None,
                        help="result JSON path; defaults to "
                             "benchmark_results/rerank_perf_<timestamp>.json")
    parser.add_argument("--label", default="",
                        help="free-form label copied into the result JSON")
    parser.add_argument("--tokenizer", default=None,
                        help="optional local tokenizers/tokenizer.json file or a "
                             "directory containing tokenizer.json; when omitted "
                             "or unavailable, /tokenize is used")
    parser.add_argument("--tokenize-url", default=None,
                        help="tokenize endpoint (default: <base-url>/tokenize)")
    parser.add_argument("--allow-failure-rate", type=failure_rate, default=0.0,
                        help="explicitly permit this measured failure rate "
                             "(default: 0.0, i.e. any measured failure exits 1)")
    parser.add_argument("--dry-run", action="store_true",
                        help="print parsed config and one sample request body; "
                             "send no HTTP requests")
    args = parser.parse_args(argv)

    args.base_url = args.base_url.rstrip("/")
    if not (args.base_url.startswith("http://") or args.base_url.startswith("https://")):
        parser.error("--base-url must start with http:// or https://")
    if args.tokenize_url:
        args.tokenize_url = args.tokenize_url.rstrip("/")
        if not (args.tokenize_url.startswith("http://") or
                args.tokenize_url.startswith("https://")):
            parser.error("--tokenize-url must start with http:// or https://")
    if args.endpoint == "score" and args.docs_per_request != 1:
        parser.error("--endpoint score measures one text_1/text_2 pair per "
                     "request; set --docs-per-request 1")
    if args.tokenizer:
        path = Path(args.tokenizer).expanduser()
        if not path.exists():
            print("WARNING: --tokenizer %r is not a local path; falling back to "
                  "the /tokenize endpoint" % args.tokenizer, file=sys.stderr)
    return args


def build_contract(args):
    base = args.base_url.rstrip("/")
    endpoint_url = base + ("/rerank" if args.endpoint == "rerank" else "/score")
    tokenize_url = args.tokenize_url or (base + "/tokenize")
    return {
        "allow_failure_rate": args.allow_failure_rate,
        "base_url": base,
        "concurrency": args.concurrency,
        "docs_per_request": args.docs_per_request,
        "endpoint": args.endpoint,
        "endpoint_url": endpoint_url,
        "label": args.label,
        "model": args.model,
        "num_requests_per_round": args.num_requests,
        "query_tokens_target": args.query_tokens,
        "rounds": args.rounds,
        "seed": args.seed,
        "timeout_s": args.timeout,
        "tokenize_url": tokenize_url,
        "tokenizer": args.tokenizer,
        "top_n": None,
        "warmup_requests": args.warmup,
    }


def make_text(rng, word_count):
    return " ".join(rng.choice(WORD_POOL) for _ in range(max(1, int(word_count))))


def request_seed(base_seed, round_no, index, warmup):
    salt = 900001 if warmup else 0
    return (int(base_seed) * 1000003 + int(round_no) * 10007 +
            int(index) * 97 + salt) % (2 ** 31 - 1)


def build_body(args, query, documents):
    if args.endpoint == "rerank":
        # top_n is intentionally omitted so the server returns one score per
        # document; the response count check below depends on that contract.
        return {"model": args.model, "query": query, "documents": documents}
    return {"model": args.model, "text_1": query, "text_2": documents[0]}


def http_post_json(url, payload, timeout):
    """POST a JSON body and return decoded JSON, or raise ClientError."""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    if requests is not None:
        try:
            response = requests.post(url, data=body, headers=headers, timeout=timeout)
        except requests.exceptions.Timeout as exc:
            raise ClientError("timeout", "request timed out after %ss: %s" %
                             (timeout, url)) from exc
        except requests.exceptions.RequestException as exc:
            raise ClientError("connection", "connection/transport error for %s: %s" %
                             (url, exc)) from exc
        raw = response.content
        status = response.status_code
        if status != 200:
            excerpt = raw[:300].decode("utf-8", "replace")
            raise ClientError("http_status", "HTTP %s from %s: %s" %
                             (status, url, excerpt), status_code=status,
                             response_excerpt=excerpt)
    else:
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.getcode()
                raw = response.read()
        except urllib.error.HTTPError as exc:
            excerpt = exc.read()[:300].decode("utf-8", "replace")
            raise ClientError("http_status", "HTTP %s from %s: %s" %
                             (exc.code, url, excerpt), status_code=exc.code,
                             response_excerpt=excerpt) from exc
        except urllib.error.URLError as exc:
            reason = exc.reason
            text = str(reason)
            if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in text.lower():
                raise ClientError("timeout", "request timed out after %ss: %s" %
                                 (timeout, url)) from exc
            raise ClientError("connection", "connection error for %s: %s" %
                             (url, text)) from exc
        except (socket.timeout, TimeoutError) as exc:
            raise ClientError("timeout", "request timed out after %ss: %s" %
                             (timeout, url)) from exc
        except OSError as exc:
            raise ClientError("connection", "connection error for %s: %s" %
                             (url, exc)) from exc
        if status != 200:
            excerpt = raw[:300].decode("utf-8", "replace")
            raise ClientError("http_status", "HTTP %s from %s: %s" %
                             (status, url, excerpt), status_code=status,
                             response_excerpt=excerpt)

    if not raw:
        raise ClientError("invalid_response", "empty response body from %s" % url)
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ClientError("invalid_response", "response from %s is not valid "
                         "JSON: %s" % (url, exc)) from exc


def validate_pooling_response(data, expected_count):
    if not isinstance(data, dict):
        raise ClientError("invalid_response",
                          "response JSON is not an object: %s" % type(data).__name__)
    results = data.get("results")
    if results is None:
        results = data.get("data")
    if not isinstance(results, list):
        raise ClientError("invalid_response", "response has no 'results' list")
    if len(results) != expected_count:
        raise ClientError("invalid_response",
                          "results count %d != expected %d" %
                          (len(results), expected_count))
    for position, item in enumerate(results):
        if not isinstance(item, dict):
            raise ClientError("invalid_response",
                              "results[%d] is not an object" % position)
        score = item.get("relevance_score")
        if score is None:
            score = item.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise ClientError("invalid_response",
                              "results[%d].relevance_score is missing or not a "
                              "number" % position)
        if not math.isfinite(float(score)):
            raise ClientError("invalid_response",
                              "results[%d].relevance_score is not finite: %r" %
                              (position, score))
        index = item.get("index")
        if index is not None:
            if isinstance(index, bool) or not isinstance(index, int):
                raise ClientError("invalid_response",
                                  "results[%d].index is not an integer" % position)
            if index < 0 or index >= expected_count:
                raise ClientError("invalid_response",
                                  "results[%d].index %d out of range [0, %d)" %
                                  (position, index, expected_count))


def measure_tokens_remote(tokenize_url, model, text, timeout):
    data = http_post_json(tokenize_url, {"model": model, "prompt": text}, timeout)
    count = None
    if isinstance(data, dict):
        value = data.get("count")
        if isinstance(value, int) and not isinstance(value, bool):
            count = value
        elif isinstance(data.get("tokens"), list):
            count = len(data["tokens"])
        elif isinstance(data.get("token_ids"), list):
            count = len(data["token_ids"])
    elif isinstance(data, list):
        count = len(data)
    if count is None or count < 1:
        raise ClientError("invalid_response",
                          "tokenize endpoint %s returned no usable token count"
                          % tokenize_url)
    return count


def load_local_tokenizer(spec):
    path = Path(spec).expanduser()
    if not path.exists():
        return None
    try:
        import tokenizers
    except ImportError:
        print("WARNING: --tokenizer was given but the optional 'tokenizers' "
              "package is not installed; falling back to /tokenize", file=sys.stderr)
        return None
    try:
        target = path
        if path.is_dir():
            target = path / "tokenizer.json"
        if not target.is_file():
            print("WARNING: %s has no tokenizer.json; falling back to /tokenize"
                  % path, file=sys.stderr)
            return None
        return tokenizers.Tokenizer.from_file(str(target))
    except Exception as exc:  # noqa: BLE001 - optional dependency, keep clear error
        print("WARNING: failed to load local tokenizer %r (%s); falling back to "
              "/tokenize" % (spec, exc), file=sys.stderr)
        return None


def build_measure(args):
    tokenizer_info = {"requested": args.tokenizer, "loaded": False,
                      "source": "server:/tokenize"}
    if args.tokenizer:
        tokenizer = load_local_tokenizer(args.tokenizer)
        if tokenizer is not None:
            tokenizer_info = {"requested": args.tokenizer, "loaded": True,
                              "source": "local-tokenizer", "path": str(args.tokenizer)}

            def measure_local(text):
                return len(tokenizer.encode(text, add_special_tokens=False).ids)
            return measure_local, tokenizer_info

    def measure_remote(text):
        return measure_tokens_remote(args.tokenize_url, args.model, text, args.timeout)
    return measure_remote, tokenizer_info


def calibrate_text(measure, target, seed, kind):
    """Adjust word count until the measured token count is within tolerance."""
    attempts = []
    best = None
    words = max(1, int(target))
    seen = set()
    for _ in range(CALIBRATION_MAX_ATTEMPTS):
        if words in seen:
            break
        seen.add(words)
        text = make_text(random.Random(seed), words)
        try:
            actual = measure(text)
        except ClientError as exc:
            raise RuntimeError("%s token calibration failed: %s" %
                               (kind, exc.message)) from exc
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("%s token calibration failed: %s: %s" %
                               (kind, type(exc).__name__, exc)) from exc
        attempts.append({"words": words, "measured_tokens": actual})
        if best is None or abs(actual - target) < abs(best["actual"] - target):
            best = {"words": words, "actual": actual}
        if abs(actual - target) <= TOKEN_TOLERANCE:
            best["within_tolerance"] = True
            break
        delta = target - actual
        words = max(1, words + delta)
    if best is None:
        raise RuntimeError("%s token calibration produced no measurement" % kind)
    if "within_tolerance" not in best:
        best["within_tolerance"] = abs(best["actual"] - target) <= TOKEN_TOLERANCE
    return {
        "target_tokens": target,
        "words": best["words"],
        "actual_tokens": best["actual"],
        "delta_tokens": best["actual"] - target,
        "within_tolerance": best["within_tolerance"],
        "tolerance_tokens": TOKEN_TOLERANCE,
        "attempts": attempts,
    }


def distribution(values):
    if not values:
        return None
    ordered = sorted(float(value) for value in values)
    count = len(ordered)

    def quantile(q):
        if count == 1:
            return ordered[0]
        position = (count - 1) * q
        low = int(math.floor(position))
        high = int(math.ceil(position))
        if low == high:
            return ordered[low]
        return ordered[low] + (ordered[high] - ordered[low]) * (position - low)

    return {
        "samples": count,
        "min": ordered[0],
        "max": ordered[-1],
        "mean": sum(ordered) / count,
        "p50": quantile(0.5),
    }


def latency_stats(values):
    if not values:
        return None
    ordered = sorted(float(value) for value in values)
    count = len(ordered)

    def quantile(q):
        if count == 1:
            return ordered[0]
        position = (count - 1) * q
        low = int(math.floor(position))
        high = int(math.ceil(position))
        if low == high:
            return ordered[low]
        return ordered[low] + (ordered[high] - ordered[low]) * (position - low)

    return {
        "samples": count,
        "p50_ms": round(quantile(0.50), 3),
        "p90_ms": round(quantile(0.90), 3),
        "p99_ms": round(quantile(0.99), 3),
        "mean_ms": round(sum(ordered) / count, 3),
        "min_ms": round(ordered[0], 3),
        "max_ms": round(ordered[-1], 3),
    }


def percentile_pair_count(args):
    if args.endpoint == "rerank":
        return args.docs_per_request
    return 1


def make_request_record(args, context, round_no, index, warmup):
    seed = request_seed(args.seed, round_no, index, warmup)
    rng = random.Random(seed)
    query = make_text(rng, context["query_words"])
    documents = [make_text(rng, context["doc_words"])
                 for _ in range(context["docs_per_request"])]
    body = build_body(args, query, documents)
    expected_count = context["docs_per_request"] if args.endpoint == "rerank" else 1
    started = time.perf_counter()
    try:
        data = http_post_json(context["endpoint_url"], body, args.timeout)
        validate_pooling_response(data, expected_count)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return {"ok": True, "latency_ms": elapsed_ms, "round": round_no,
                "request_index": index}
    except ClientError as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return {
            "ok": False,
            "latency_ms": elapsed_ms,
            "round": round_no,
            "request_index": index,
            "kind": exc.kind,
            "http_status": exc.status_code,
            "message": (exc.message or "")[:500],
        }
    except Exception as exc:  # noqa: BLE001 - never lose a failed request
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return {
            "ok": False,
            "latency_ms": elapsed_ms,
            "round": round_no,
            "request_index": index,
            "kind": "client_error",
            "http_status": None,
            "message": ("%s: %s" % (type(exc).__name__, exc))[:500],
        }


def run_batch(args, context, round_no, count, warmup=False):
    result = {
        "attempted": count,
        "successes": 0,
        "failures": 0,
        "latencies_ms": [],
        "failure_details": [],
        "duration_s": 0.0,
        "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "ended_at": None,
    }
    if count <= 0:
        result["ended_at"] = result["started_at"]
        return result
    started = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(
            max_workers=min(args.concurrency, count)) as pool:
        futures = [
            pool.submit(make_request_record, args, context, round_no, index, warmup)
            for index in range(count)
        ]
        for future in concurrent.futures.as_completed(futures):
            try:
                record = future.result()
            except Exception as exc:  # noqa: BLE001 - defensive
                record = {
                    "ok": False, "latency_ms": 0.0, "round": round_no,
                    "request_index": -1, "kind": "client_error",
                    "http_status": None,
                    "message": ("%s: %s" % (type(exc).__name__, exc))[:500],
                }
            if record["ok"]:
                result["successes"] += 1
                result["latencies_ms"].append(record["latency_ms"])
            else:
                result["failures"] += 1
                result["failure_details"].append({
                    "round": "warmup" if warmup else round_no,
                    "request_index": record["request_index"],
                    "kind": record["kind"],
                    "http_status": record["http_status"],
                    "elapsed_ms": round(record["latency_ms"], 3),
                    "message": record["message"],
                })
    result["duration_s"] = time.perf_counter() - started
    result["ended_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    return result


def summarize_batch(raw, args, context, round_no=None, warmup=False):
    duration = raw["duration_s"]
    successes = raw["successes"]
    pairs_per_request = percentile_pair_count(args)
    tokens_per_request = context["tokens_per_request"]
    throughput = {
        "requests_per_s": round(successes / duration, 3) if duration > 0 else 0.0,
        "pairs_per_s": round(successes * pairs_per_request / duration, 3)
        if duration > 0 else 0.0,
        "tokens_per_s": round(successes * tokens_per_request / duration, 3)
        if duration > 0 else 0.0,
    }
    record = {
        "attempted": raw["attempted"],
        "successes": successes,
        "failures": raw["failures"],
        "samples": len(raw["latencies_ms"]),
        "duration_s": round(duration, 6),
        "started_at": raw["started_at"],
        "ended_at": raw["ended_at"],
        "latency_ms": latency_stats(raw["latencies_ms"]),
        "throughput": throughput,
    }
    if warmup:
        record["stage"] = "warmup"
    else:
        record["round"] = round_no
        record["stage"] = "measured"
    return record


def write_json(path, payload):
    target = Path(path)
    if target.parent and str(target.parent) not in ("", "."):
        target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True,
                      allow_nan=False) + "\n"
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, target)


def dry_run(args, contract):
    print("=== rerank_perf dry-run: parsed configuration ===", flush=True)
    print(json.dumps(contract, ensure_ascii=False, indent=2, sort_keys=True), flush=True)
    rng = random.Random(args.seed)
    query = make_text(rng, args.query_tokens)
    documents = [make_text(random.Random(args.seed + 1000 + index), args.doc_tokens)
                 for index in range(args.docs_per_request)]
    body = build_body(args, query, documents)
    print("\n=== sample request body (not sent; no /tokenize calibration) ===",
          flush=True)
    print(json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True), flush=True)
    print("\nNOTE: text lengths above use --*-tokens as a word-count estimate; "
          "a real run calibrates them through /tokenize.", flush=True)
    return 0


def print_summary(record):
    overall = record["overall"]
    throughput = overall["throughput"]
    latency = overall["latency_ms"]
    print("\n=== overall (warmup excluded) ===", flush=True)
    print("attempted=%d successes=%d failures=%d duration_s=%.3f" %
          (overall["attempted"], overall["successes"], overall["failures"],
           overall["duration_s"]), flush=True)
    print("requests/s=%.3f pairs/s=%.3f input_tokens/s=%.3f" %
          (throughput["requests_per_s"], throughput["pairs_per_s"],
           throughput["tokens_per_s"]), flush=True)
    if latency is not None:
        print("latency_ms p50=%.3f p90=%.3f p99=%.3f mean=%.3f max=%.3f" %
              (latency["p50_ms"], latency["p90_ms"], latency["p99_ms"],
               latency["mean_ms"], latency["max_ms"]), flush=True)
    else:
        print("latency_ms: no successful measured request", flush=True)
    status = record["run_status"]
    print("failure_rate=%.6f allowed=%.6f exit_code=%d" %
          (status["measured_failure_rate"], status["allowed_failure_rate"],
           status["exit_code"]), flush=True)
    if status["failure_reasons"]:
        print("failure reasons:", flush=True)
        for reason in status["failure_reasons"]:
            print("  - %s" % reason, flush=True)


def execute(args):
    contract = build_contract(args)
    # build_contract resolves the default tokenize URL; keep args consistent.
    args.tokenize_url = contract["tokenize_url"]
    if args.dry_run:
        return dry_run(args, contract)

    started_wall = time.time()
    started_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
    started_local = datetime.now().astimezone().isoformat(timespec="seconds")

    print("rerank_perf: %s %s" % (args.endpoint.upper(), contract["endpoint_url"]),
          flush=True)
    print("model=%s concurrency=%d num_requests=%d rounds=%d warmup=%d "
          "docs_per_request=%d" %
          (args.model, args.concurrency, args.num_requests, args.rounds,
           args.warmup, args.docs_per_request), flush=True)

    measure, tokenizer_info = build_measure(args)
    print("token calibration source: %s" % tokenizer_info["source"], flush=True)
    try:
        query_calibration = calibrate_text(
            measure, args.query_tokens, args.seed * 1009 + 17, "query")
        document_calibration = calibrate_text(
            measure, args.doc_tokens, args.seed * 1013 + 29, "document")
        probe_documents = [
            make_text(random.Random(args.seed * 1019 + 31 + index), document_calibration["words"])
            for index in range(min(args.docs_per_request, MAX_DOC_TOKEN_SAMPLES))
        ]
        document_samples = [measure(text) for text in probe_documents]
    except (RuntimeError, ClientError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr, flush=True)
        return 1

    if not query_calibration["within_tolerance"]:
        print("ERROR: query could not be calibrated to %d +/- %d tokens (got %d); "
              "refusing to label the workload incorrectly" %
              (args.query_tokens, TOKEN_TOLERANCE,
               query_calibration["actual_tokens"]), file=sys.stderr, flush=True)
        return 1
    if not document_calibration["within_tolerance"]:
        print("ERROR: document could not be calibrated to %d +/- %d tokens "
              "(got %d); refusing to label the workload incorrectly" %
              (args.doc_tokens, TOKEN_TOLERANCE,
               document_calibration["actual_tokens"]), file=sys.stderr, flush=True)
        return 1

    document_distribution = distribution(document_samples)
    violations = [value for value in document_samples
                  if abs(value - args.doc_tokens) > TOKEN_TOLERANCE]
    if violations:
        print("WARNING: %d/%d sampled documents are outside +/-%d tokens "
              "(target %d, samples min=%d max=%d)" %
              (len(violations), len(document_samples), TOKEN_TOLERANCE,
               args.doc_tokens, min(document_samples), max(document_samples)),
              file=sys.stderr, flush=True)

    document_mean = (sum(document_samples) / len(document_samples)
                     if document_samples else document_calibration["actual_tokens"])
    tokens_per_request = query_calibration["actual_tokens"] + \
        args.docs_per_request * document_mean

    token_stats = {
        "tolerance_tokens": TOKEN_TOLERANCE,
        "source": tokenizer_info["source"],
        "tokenizer": tokenizer_info,
        "query": query_calibration,
        "documents": {
            "target_tokens": args.doc_tokens,
            "words": document_calibration["words"],
            "calibration_actual_tokens": document_calibration["actual_tokens"],
            "within_tolerance": document_calibration["within_tolerance"],
            "tolerance_tokens": TOKEN_TOLERANCE,
            "attempts": document_calibration["attempts"],
            "sample_distribution": document_distribution,
            "samples_outside_tolerance": len(violations),
        },
        "tokens_per_request_estimate": round(tokens_per_request, 3),
    }

    print("query tokens: target=%d actual=%d words=%d within_tolerance=%s" %
          (args.query_tokens, query_calibration["actual_tokens"],
           query_calibration["words"], query_calibration["within_tolerance"]),
          flush=True)
    print("document tokens: target=%d calibration_actual=%d words=%d "
          "samples=%s within_tolerance=%s" %
          (args.doc_tokens, document_calibration["actual_tokens"],
           document_calibration["words"], document_distribution,
           document_calibration["within_tolerance"]), flush=True)

    context = {
        "docs_per_request": args.docs_per_request,
        "doc_words": document_calibration["words"],
        "endpoint_url": contract["endpoint_url"],
        "query_words": query_calibration["words"],
        "tokens_per_request": tokens_per_request,
    }

    warmup_raw = None
    if args.warmup > 0:
        print("warmup: %d requests (excluded from metrics)" % args.warmup, flush=True)
        try:
            warmup_raw = run_batch(args, context, 0, args.warmup, warmup=True)
        except Exception as exc:  # noqa: BLE001
            warmup_raw = {
                "attempted": args.warmup, "successes": 0, "failures": args.warmup,
                "latencies_ms": [], "failure_details": [{
                    "round": "warmup", "request_index": -1,
                    "kind": "client_error", "http_status": None,
                    "elapsed_ms": 0.0,
                    "message": ("%s: %s" % (type(exc).__name__, exc))[:500],
                }], "duration_s": 0.0,
                "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "ended_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            }
        warmup_summary = summarize_batch(warmup_raw, args, context, warmup=True)
        print("warmup: attempted=%d successes=%d failures=%d duration_s=%.3f" %
              (warmup_raw["attempted"], warmup_raw["successes"],
               warmup_raw["failures"], warmup_raw["duration_s"]), flush=True)
    else:
        warmup_summary = {"stage": "warmup", "enabled": False, "attempted": 0,
                          "successes": 0, "failures": 0, "samples": 0,
                          "duration_s": 0.0, "latency_ms": None,
                          "throughput": {"requests_per_s": 0.0, "pairs_per_s": 0.0,
                                         "tokens_per_s": 0.0}}

    rounds = []
    measured_latencies = []
    measured_attempts = 0
    measured_successes = 0
    measured_failures = 0
    measured_duration = 0.0
    failure_details = []
    if warmup_raw is not None:
        failure_details.extend(warmup_raw["failure_details"])

    for round_no in range(1, args.rounds + 1):
        print("round %d/%d: %d requests at concurrency %d" %
              (round_no, args.rounds, args.num_requests, args.concurrency), flush=True)
        try:
            raw = run_batch(args, context, round_no, args.num_requests)
        except Exception as exc:  # noqa: BLE001 - retain the failed round
            message = "%s: %s" % (type(exc).__name__, exc)
            print("ERROR: round %d could not be executed: %s" %
                  (round_no, message), file=sys.stderr, flush=True)
            rounds.append({
                "round": round_no, "stage": "measured", "status": "error",
                "attempted": 0, "successes": 0, "failures": 0, "samples": 0,
                "duration_s": 0.0, "error": message, "latency_ms": None,
                "throughput": {"requests_per_s": 0.0, "pairs_per_s": 0.0,
                               "tokens_per_s": 0.0},
            })
            continue

        summary = summarize_batch(raw, args, context, round_no=round_no)
        summary["status"] = "ok"
        rounds.append(summary)
        measured_latencies.extend(raw["latencies_ms"])
        measured_attempts += raw["attempted"]
        measured_successes += raw["successes"]
        measured_failures += raw["failures"]
        measured_duration += raw["duration_s"]
        failure_details.extend(raw["failure_details"])
        latency = summary["latency_ms"]
        print("round %d: attempted=%d successes=%d failures=%d samples=%d "
              "duration_s=%.3f" %
              (round_no, summary["attempted"], summary["successes"],
               summary["failures"], summary["samples"], summary["duration_s"]),
              flush=True)
        if latency is not None:
            print("  requests/s=%.3f pairs/s=%.3f input_tokens/s=%.3f "
                  "p50=%.3fms p90=%.3fms p99=%.3fms mean=%.3fms max=%.3fms" %
                  (summary["throughput"]["requests_per_s"],
                   summary["throughput"]["pairs_per_s"],
                   summary["throughput"]["tokens_per_s"],
                   latency["p50_ms"], latency["p90_ms"], latency["p99_ms"],
                   latency["mean_ms"], latency["max_ms"]), flush=True)
        else:
            print("  no successful request in this round", flush=True)

    overall_latency = latency_stats(measured_latencies)
    pairs_per_request = percentile_pair_count(args)
    overall_throughput = {
        "requests_per_s": round(measured_successes / measured_duration, 3)
        if measured_duration > 0 else 0.0,
        "pairs_per_s": round(measured_successes * pairs_per_request /
                             measured_duration, 3) if measured_duration > 0 else 0.0,
        "tokens_per_s": round(measured_successes * tokens_per_request /
                              measured_duration, 3)
        if measured_duration > 0 else 0.0,
    }
    overall = {
        "attempted": measured_attempts,
        "successes": measured_successes,
        "failures": measured_failures,
        "samples": len(measured_latencies),
        "duration_s": round(measured_duration, 6),
        "rounds": args.rounds,
        "executed_rounds": len([item for item in rounds
                                if item.get("status") == "ok"]),
        "latency_ms": overall_latency,
        "throughput": overall_throughput,
    }

    measured_failure_rate = (float(measured_failures) / measured_attempts
                             if measured_attempts > 0 else 1.0)
    failure_reasons = []
    if warmup_raw is not None and warmup_raw["failures"] > 0:
        failure_reasons.append("warmup had %d failed request(s)" %
                               warmup_raw["failures"])
    if len(rounds) != args.rounds:
        failure_reasons.append("only %d/%d rounds recorded" %
                               (len(rounds), args.rounds))
    if any(item.get("status") != "ok" for item in rounds):
        failure_reasons.append("one or more rounds could not be executed")
    if measured_attempts == 0:
        failure_reasons.append("no measured requests were executed")
    if measured_successes == 0 and measured_attempts > 0:
        failure_reasons.append("all measured requests failed")
    if measured_failure_rate > args.allow_failure_rate + 1e-12:
        failure_reasons.append(
            "measured failure rate %.6f exceeds allowed %.6f" %
            (measured_failure_rate, args.allow_failure_rate))
    exit_code = 0 if not failure_reasons else 1

    finished_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
    finished_local = datetime.now().astimezone().isoformat(timespec="seconds")
    service = {
        "base_url": contract["base_url"],
        "endpoint": args.endpoint,
        "endpoint_url": contract["endpoint_url"],
        "model": args.model,
        "tokenize_url": contract["tokenize_url"],
    }
    output_path = args.output_json
    if not output_path:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = str(Path("benchmark_results") /
                          ("rerank_perf_%s.json" % stamp))

    source = "requests" if requests is not None else "urllib"
    result = {
        "schema_version": SCHEMA_VERSION,
        "output_json": output_path,
        "label": args.label,
        "contract": contract,
        "service": service,
        "timestamps": {
            "started_at_utc": started_utc,
            "started_at_local": started_local,
            "finished_at_utc": finished_utc,
            "finished_at_local": finished_local,
            "started_epoch_s": started_wall,
            "finished_epoch_s": time.time(),
        },
        "token_stats": token_stats,
        "warmup": warmup_summary,
        "rounds": rounds,
        "overall": overall,
        "software_versions": {
            "client": "",
            "server": "",
            "vllm": "",
            "tokenizer": "",
            "git_commit": "",
        },
        "client_runtime": {
            "python": sys.version.split()[0],
            "http_backend": source,
        },
        "failure_details": failure_details[:MAX_FAILURE_DETAILS],
        "failure_details_truncated": len(failure_details) > MAX_FAILURE_DETAILS,
        "run_status": {
            "allowed_failure_rate": args.allow_failure_rate,
            "exit_code": exit_code,
            "expected_rounds": args.rounds,
            "executed_rounds": overall["executed_rounds"],
            "measured_attempts": measured_attempts,
            "measured_successes": measured_successes,
            "measured_failures": measured_failures,
            "measured_failure_rate": measured_failure_rate,
            "warmup_failures": (warmup_raw["failures"] if warmup_raw else 0),
            "failure_reasons": failure_reasons,
        },
    }

    try:
        write_json(output_path, result)
    except (OSError, ValueError) as exc:
        print("ERROR: could not write result JSON to %s: %s" %
              (output_path, exc), file=sys.stderr, flush=True)
        return 1
    print_summary(result)
    print("result JSON: %s" % output_path, flush=True)
    if failure_details:
        print("failure samples (at most %d of %d):" %
              (min(len(failure_details), MAX_FAILURE_DETAILS),
               len(failure_details)), flush=True)
        for detail in failure_details[:5]:
            print("  round=%s request=%s kind=%s http=%s elapsed_ms=%s message=%s" %
                  (detail["round"], detail["request_index"], detail["kind"],
                   detail["http_status"], detail["elapsed_ms"],
                   detail["message"]), flush=True)
    return exit_code


def main(argv=None):
    args = parse_args(argv)
    try:
        return execute(args)
    except KeyboardInterrupt:
        print("interrupted by user", file=sys.stderr, flush=True)
        return 130


if __name__ == "__main__":
    sys.exit(main())
