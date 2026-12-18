"""Parallel round-trip translation and QA evaluation runner."""

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from loop_helpers import (
    MetricsRunner, RateLimitError, apply_noise, call_llm,
    parse_judge_json, resolve_backend,
)

CONDITIONS = [("none", 0.0), ("char", 0.2), ("char", 0.4), ("word", 0.2), ("word", 0.4)]
CSV_COLUMNS = [
    "text", "noise", "level", "cosine_sim", "levenshtein_sim",
    "judge_score", "meaning_preserved", "input_tokens",
    "output_tokens", "cost_usd", "seconds",
]


def load_prompts(version: str) -> dict[str, str]:
    base = Path("versions") / version
    return {
        "fr": (base / "translator-fr.md").read_text(encoding="utf-8").strip(),
        "he": (base / "translator-he.md").read_text(encoding="utf-8").strip(),
        "en": (base / "translator-en.md").read_text(encoding="utf-8").strip(),
        "judge": Path("versions/judge.md").read_text(encoding="utf-8").strip(),
    }


def _sum_costs(costs: list[float | None]) -> float | None:
    vals = [c for c in costs if c is not None]
    return round(sum(vals), 6) if vals else None


def run_single(
    backend: str, exe: str, prompts: dict[str, str], metrics: MetricsRunner,
    text_path: Path, noise_type: str, level: float, seed: int,
) -> dict:
    """Run noise -> FR -> HE -> EN -> Judge for one (text, condition) pair."""
    t0 = time.perf_counter()
    original = text_path.read_text(encoding="utf-8").strip()
    noisy = apply_noise(original, noise_type, level, seed)

    french, in1, out1, c1 = call_llm(backend, exe, "translator", prompts["fr"], noisy)
    hebrew, in2, out2, c2 = call_llm(backend, exe, "translator", prompts["he"], french)
    final, in3, out3, c3 = call_llm(backend, exe, "translator", prompts["en"], hebrew)

    cos_sim, lev_sim = metrics.compute(text_path, final)
    metric_note = (
        f"cosine_sim={cos_sim}, levenshtein_sim={lev_sim}"
        if cos_sim is not None
        else "Local uv/PyTorch metrics unavailable; set cosine_sim and levenshtein_sim to null."
    )
    judge_input = (
        f"ORIGINAL:\n{original}\n\nFINAL:\n{final}\n\n"
        f"LOCAL_METRICS: {metric_note}\nEvaluate using the rubric and reply ONLY with JSON."
    )
    judge_raw, in4, out4, c4 = call_llm(backend, exe, "judge", prompts["judge"], judge_input)
    judge = parse_judge_json(judge_raw)
    judge["cosine_sim"], judge["levenshtein_sim"] = cos_sim, lev_sim

    return {
        "text": text_path.stem, "noise": noise_type, "level": level, "seed": seed,
        "backend": backend, "original": original, "noisy": noisy,
        "french": french, "hebrew": hebrew, "final": final, "judge": judge,
        "cosine_sim": cos_sim, "levenshtein_sim": lev_sim,
        "judge_score": judge.get("score"),
        "meaning_preserved": judge.get("meaning_preserved"),
        "input_tokens": in1 + in2 + in3 + in4,
        "output_tokens": out1 + out2 + out3 + out4,
        "cost_usd": _sum_costs([c1, c2, c3, c4]),
        "seconds": round(time.perf_counter() - t0, 2),
    }


def run_batch(
    backend: str, exe: str, prompts: dict[str, str], metrics: MetricsRunner,
    jobs: list[tuple[Path, str, float]], seed: int, workers: int,
) -> list[dict]:
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [
            pool.submit(run_single, backend, exe, prompts, metrics, p, n, lv, seed)
            for p, n, lv in jobs
        ]
        for fut in as_completed(futs):
            rec = fut.result()
            results.append(rec)
            print(f"  done {rec['text']} {rec['noise']} {rec['level']} score={rec['judge_score']} ({rec['seconds']}s)", flush=True)
    return results


def write_outputs(version: str, records: list[dict]) -> tuple[Path, Path]:
    order = {cond: idx for idx, cond in enumerate(CONDITIONS)}
    records.sort(key=lambda r: (r["text"], order[(r["noise"], r["level"])]))

    log_path = Path("runs") / f"log-{version}.jsonl"
    csv_path = Path("results") / f"{version}.csv"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    with log_path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for rec in records:
            writer.writerow({k: ("" if rec.get(k) is None else rec.get(k)) for k in CSV_COLUMNS})
    return log_path, csv_path


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Run round-trip translation evaluation grid.")
    parser.add_argument("--version", choices=("A", "B"), required=True)
    parser.add_argument("--backend", choices=("auto", "claude", "gemini", "agy"), default="auto")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    backend, exe = resolve_backend(args.backend)
    print(f"Using backend={backend} ({exe})", flush=True)
    prompts = load_prompts(args.version)
    metrics = MetricsRunner()
    texts = sorted(Path("texts").glob("t*.txt"))
    jobs = [(p, n, lv) for p in texts for n, lv in CONDITIONS]

    try:
        records = run_batch(backend, exe, prompts, metrics, jobs, args.seed, args.workers)
    except RateLimitError as exc:
        print(f"Rate limit hit ({exc}); falling back to 2 workers on t1, t2.", file=sys.stderr)
        subset = [p for p in texts if p.stem in {"t1", "t2"}]
        fallback_jobs = [(p, n, lv) for p in subset for n, lv in CONDITIONS]
        records = run_batch(backend, exe, prompts, metrics, fallback_jobs, args.seed, 2)

    log_path, csv_path = write_outputs(args.version, records)
    print(f"Completed {len(records)} loops -> {log_path} and {csv_path}")


if __name__ == "__main__":
    main()
