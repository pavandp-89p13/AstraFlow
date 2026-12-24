# Comparative Benchmark Results Directory

This directory stores **only genuine, observed comparative benchmark artifacts** produced by `python benchmarks/run_comparison.py`.

- **Current observed runs (`runs.jsonl`):** `0` (file is intentionally absent until real paired runs are executed).
- **Run plan (`run_plan.json`):** Seeded randomized execution order (`3` trials × `10` tasks × `3` configs = `90` planned entries; `gpt_astra` marked `blocked_model_unavailable`).
- **Summary (`summary.json`):** Computed strictly from observed runs (`null` for missing metrics; never fabricated).
- **Charts (`charts/*.svg`):** Generated directly from `runs.jsonl`; missing configurations display explicit dashed `NO DATA (n=0)` slots rather than fake bars.

Baseline round records (`round_id: "r1-baseline"`) are append-only and must never be overwritten when evaluating improvement rounds (`--round-id r2-improvement`).
