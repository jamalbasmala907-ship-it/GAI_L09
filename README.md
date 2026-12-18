# GAI_L09 — Round-Trip Translation Evaluation & Noise Robustness

**Domain:** Information Systems and Technology Management  
**Pipeline:** English → French → Hebrew → English (isolated blind steps) + Independent QA Judge

---

## Overview (Steps 1–11)

1. **Test Set (`texts/t1.txt`–`t4.txt`):** Four UTF-8 English texts (83–90 words each, fictitious names only, no private data) spanning four genres: academic abstract (`t1`), short news item (`t2`), idiom-rich informal paragraph (`t3`), and entity/date/negation-dense factual report (`t4`).
2. **Baseline Sub-Agents — Version A (`.claude/agents/translator-*.md`, `versions/A/`):** Minimal one-line translation prompts (`English→French`, `French→Hebrew`, `Hebrew→English`) with `tools: Read` and `model: haiku`.
3. **Blind vs. Same-Session Loop (`runs/t1-loop.md`):** Running `t1.txt` through isolated blind sub-agents produced **15 lexical/semantic divergences** (including role inflation `technology managers` → `chief technology officers`), whereas translating the same Hebrew output inside the original session produced only **6 divergences**, directly demonstrating **context leakage**.
4. **Deterministic Noise Injection (`noise.py`):** Standard-library-only UTF-8 CLI (`char_noise` with QWERTY neighbor replace/delete/swap; `word_noise` with unrelated English word substitution), preserving punctuation and deterministic for a given `--seed` (`42`). Demonstrated on `t4.txt` at 20% and 40%.
5. **Embedding & Edit-Distance Metrics (`judge_tools.py`):** Inline `# /// script` tool declaring `sentence-transformers` (`paraphrase-multilingual-MiniLM-L12-v2`) and `rapidfuzz` for `levenshtein_sim`, `cosine_sim`, and `cosine_dist` (syntax-verified; blocked locally by Windows Application Control—see [Environment Notes](#environment-notes)).
6. **Independent QA Judge (`.claude/agents/judge.md`, `versions/judge.md`):** Isolated judge comparing only `ORIGINAL` and `FINAL` (never intermediate translations) against a structured JSON rubric (`score`, `meaning_preserved`, `names_ok`, `numbers_ok`, `negation_ok`, `invented`). Validated on `runs/judge-check/orig.txt` vs `r3.txt`, where it caught both `Dr. Cohen` → `Dr. Kahn` and the flipped negation (`score: 1`, `meaning_preserved: false`).
7. **Automated Evaluation Grid (`run_loop.py`, `loop_helpers.py`):** Multi-backend (`--backend auto|claude|gemini|agy`) 4-worker parallel runner (with automatic 2-worker `t1`/`t2` fallback on 429/rate limits) across 4 texts × 5 noise conditions (`none 0.0`, `char 0.2`, `char 0.4`, `word 0.2`, `word 0.4`; `seed=42`, noise applied before `translator-fr` only). Executed full 20-loop Version A grid → `runs/log-A.jsonl` and `results/A.csv`.
8. **Visualization (`plot.py`):** Standard-library-only UTF-8 PNG chart generator rendering two-panel noise robustness curves (`Character Noise` vs. `Word Noise`, 0–40%) while gracefully handling missing `cosine_sim`/`levenshtein_sim`. Generated `results/noise-A.png`.
9. **Human-vs-Judge Calibration (`results/human-A.csv`):** Stratified 5-row sample across `t1`–`t4` and all five conditions scored blindly by a human evaluator against the LLM judge (`80.0%` exact score agreement, `100.0%` within-1 & `meaning_preserved` agreement, `MAE = 0.20`).
10. **Prompt Iteration — Version B (`versions/B/translator-*.md`):** Eight-line fidelity-hardened prompts requiring strict preservation of names, numbers, dates, negations, and exact roles/titles while forbidding invention. Executed full 20-loop Version B grid → `runs/log-B.jsonl`, `results/B.csv`, and `results/noise-B.png`.
11. **Documentation & 10/90 Audit (`README.md`):** Consolidated comparison, visual artifacts, environment constraints, and audit summary below.

---

## Test Set Summary

| File | Genre | Words | Names | Numbers / Dates | Negations |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `texts/t1.txt` | Academic abstract | 86 | None | `142`, `three` | `did not` |
| `texts/t2.txt` | Short news item | 83 | `Maya Lindholm`, `Veridian Systems`, `Kestrel Data`, `Digital Infrastructure Forum` | `48 million`, `20 percent`, `2028` | `will not` |
| `texts/t3.txt` | Idiom-rich informal | 90 | None | `one`, `Half` | `nobody` |
| `texts/t4.txt` | Factual cybersecurity report | 85 | `Daniel Okafor`, `Hannah Kowalski`, `Northbridge Logistics` | `March 14, 2025`, `18`, `340`, `four`, `250,000`, `six` | `did not`, `never` |

---

## Repository Structure

```text
L09/
├── .claude/agents/
│   ├── judge.md
│   ├── translator-en.md
│   ├── translator-fr.md
│   └── translator-he.md
├── texts/
│   ├── t1.txt .. t4.txt
├── versions/
│   ├── A/translator-{fr,he,en}.md
│   ├── B/translator-{fr,he,en}.md
│   └── judge.md
├── runs/
│   ├── judge-check/{orig.txt,r1.txt,r3.txt,blocked-note.txt}
│   ├── t1-loop.md
│   ├── log-A.jsonl
│   └── log-B.jsonl
├── results/
│   ├── A.csv
│   ├── B.csv
│   ├── human-A.csv
│   ├── noise-A.png
│   └── noise-B.png
├── screenshots/
│   ├── noise-t4-demo.png
│   └── noise-t4-demo.txt
├── noise.py
├── judge_tools.py
├── loop_helpers.py
├── run_loop.py
├── plot.py
├── PRD.md
└── README.md
```

---

## Visual Artifacts

### Noise Injection Demo (`texts/t4.txt`, `seed=42`)
![Noise Demo on t4.txt](screenshots/noise-t4-demo.png)

### Noise Robustness — Version A vs. Version B
![Version A Noise Robustness](results/noise-A.png)

![Version B Noise Robustness](results/noise-B.png)

---

## Results: Version A vs. Version B (`n = 20` loops each)

| Metric | Version A (`results/A.csv`) | Version B (`results/B.csv`) | Delta (B − A) |
| :--- | :---: | :---: | :---: |
| **Mean `judge_score` (all 20)** | 2.95 | 2.95 | 0.00 |
| **% `meaning_preserved`** | 60.0% (12/20) | 60.0% (12/20) | 0.0 pp |
| Mean score — `none 0.0` | 4.75 | 4.75 | 0.00 |
| Mean score — `char 0.2` | 4.50 | 4.25 | −0.25 |
| Mean score — `char 0.4` | 3.50 | **3.75** | **+0.25** |
| Mean score — `word 0.2` / `0.4` | 1.00 / 1.00 | 1.00 / 1.00 | 0.00 / 0.00 |
| **Total `input_tokens`** | 865,048 | 847,351 | −17,697 (−2.0%) |
| **Total `output_tokens`** | 89,633 | 99,986 | +10,353 (+11.6%) |
| **Total `seconds` (sum of 20 loops)** | 2,007.77s | 3,024.68s | +1,016.91s (+50.6%) |

**Interpretation:** Word noise is far more destructive than character noise—dropping mean normalized judge scores immediately from `0.95` to the `0.20` floor at 20% word noise, whereas character noise degrades gradually (`0.95 → 0.90 → 0.70` in A; `0.95 → 0.85 → 0.75` in B). Version B tightened fidelity under heavy character corruption (`char 0.4`: `3.50 → 3.75`) and resolved role inflation on clean `t1` (`4 → 5`), while using ~11.6% more output tokens and ~50.6% longer summed runtime.

---

## Human vs. Judge Calibration (`results/human-A.csv`, `n = 5`)

| # | Text | Noise | Level | Human Score | Judge Score | `\|Human − Judge\|` | Human Meaning | Judge Meaning |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `t1` | `none` | 0.0 | 5 | 4 | 1 | True | True |
| 2 | `t3` | `char` | 0.2 | 5 | 5 | 0 | True | True |
| 3 | `t4` | `char` | 0.4 | 3 | 3 | 0 | True | True |
| 4 | `t2` | `word` | 0.2 | 1 | 1 | 0 | False | False |
| 5 | `t3` | `word` | 0.4 | 1 | 1 | 0 | False | False |

- **Exact score agreement:** **80.0%** (4/5)
- **Within-1 score agreement:** **100.0%** (5/5)
- **`meaning_preserved` agreement:** **100.0%** (5/5)
- **Mean `|human − judge|`:** **0.20**

---

## Environment Notes

- **Windows Application Control (WDAC / Smart App Control):** Blocked `uv run` script venv launchers (`os error 4551`) and PyTorch's compiled extension (`torch._C` DLL load failed). WSL is not installed on this machine and was skipped (see `runs/judge-check/blocked-note.txt`). Consequently, `judge_tools.py` is committed and syntax-verified (72 lines), `plot.py` uses a zero-dependency standard-library PNG renderer, and `cosine_sim` / `levenshtein_sim` are recorded safely as `null` in `runs/log-*.jsonl` and empty in `results/*.csv`.
- **CLI Backend Fallback (`--backend auto`):** Neither `claude` (not installed) nor authenticated `gemini` (missing auth config) was available locally, so `run_loop.py` automatically selected `agy` (Antigravity CLI), running every translation step (`--effort low`) and judge step (`--effort medium`) in a fresh, isolated non-interactive invocation with no tools and no intermediate steps leaked to the judge.
- **Cost Telemetry:** `agy --output-format json` reports `input_tokens` and `output_tokens` but omits USD cost, so `cost_usd` is recorded safely as `null` (JSONL) / empty (CSV).

---

## Reproducing Commands

```powershell
uv run noise.py texts\t4.txt --type char word --level 0.2 0.4 --seed 42
uv run run_loop.py --version A --backend auto
uv run run_loop.py --version B --backend auto
uv run plot.py --version A
uv run plot.py --version B
# On a host without WDAC blocking uv/PyTorch:
uv run judge_tools.py runs\judge-check\orig.txt runs\judge-check\r3.txt
```

---

## 10/90 Audit Summary

- **90% Core Pipeline Delivered & Verified:**
  - **Tokens & Runtime (40 loops / 160 isolated LLM calls):** `1,712,399` total input tokens (`865,048` A + `847,351` B), `189,619` total output tokens (`89,633` A + `99,986` B), `5,032.45s` summed loop time (`2,007.77s` A / ~8m 56s wall-clock; `3,024.68s` B / ~13m 30s wall-clock at 4 parallel workers, 0 rate-limit failures).
  - **Quality & Calibration:** All 40 JSONL traces and CSV rows are complete, UTF-8, and verified; LLM judge calibration closely matches human judgment (`80%` exact, `100%` within-1, `MAE = 0.20`); character-noise robustness improves at `char 0.4` under Version B (`3.50 → 3.75`).
- **10% Remaining Risks & Gaps:**
  1. **Blocked local embedding/edit metrics:** `cosine_sim` and `levenshtein_sim` remain unpopulated locally until `judge_tools.py` is executed in WSL/Linux or after updating Windows Application Control.
  2. **Unavailable USD cost reporting:** `cost_usd` is empty under `agy`; exact spend tracking requires Claude CLI or billing-API integration.
  3. **Entity hallucination under extreme character noise:** At `char 0.4`, severely scrambled proper names (e.g., `Daniel Okafor` → `ael Ouafro`) can still trigger plausible-sounding name substitution even when numbers, dates, and negations survive.
  4. **Calibration scope:** Human audit covered `n = 5` rows from Version A only (not Version B) and used a single noise seed (`42`) on the `agy` fallback backend rather than Claude Haiku/Sonnet.
