# Product Requirements Document (PRD) — GAI_L09

| Field | Value |
| :--- | :--- |
| **Project** | GAI_L09 — Round-Trip Translation Evaluation & Noise Robustness Pipeline |
| **Author** | Basmala Jamal |
| **Institution / Course** | Bar-Ilan University — Dr. Yoram Segal, Generative AI (GAI L09) |
| **Domain** | Information Systems and Technology Management |
| **Repository** | <https://github.com/jamalbasmala907-ship-it/GAI_L09.git> |
| **Status** | Completed & Audited (Steps 1–11) |
| **Encoding Standard** | UTF-8 across all source, prompt, data, log, and report files |

---

## 1. Executive Summary & Scope

### 1.1 Objective
**GAI_L09** specifies, implements, and empirically evaluates an automated round-trip translation quality-assurance system (`English → French → Hebrew → English`) tailored to **Information Systems and Technology Management**. The system measures semantic and factual degradation under controlled input noise, validates blind multi-agent isolation against same-session context leakage, calibrates an independent LLM QA judge against human ground truth, and evaluates prompt-engineering gains between a minimal baseline (**Version A**) and a fidelity-hardened specification (**Version B**).

### 1.2 End-to-End Scope (Steps 1–11)

| Step | Deliverable | Functional Requirement & Outcome |
| :-: | :--- | :--- |
| **1** | Evaluation Corpus (`texts/t1.txt`–`t4.txt`) | 4 UTF-8 English texts (83–90 words each, fictitious entities only): academic abstract (`t1`), enterprise IT news (`t2`), idiom-rich informal paragraph (`t3`), and factual cybersecurity report with 2+ person names, numbers, full date, and 2 negations (`t4`). |
| **2** | Baseline Translator Agents (`versions/A/`, `.claude/agents/translator-*.md`) | One-line Version A prompts for `translator-fr` (`EN→FR`), `translator-he` (`FR→HE`), and `translator-en` (`HE→EN`), configured with `tools: Read` and `model: haiku`. |
| **3** | Blind Loop vs. Context Leakage (`runs/t1-loop.md`) | Isolated `EN→FR→HE→EN` round-trip on `t1.txt` compared against in-session back-translation. Blind chain exhibited **15 divergences** (including `technology managers` → `chief technology officers`), whereas same-session back-translation had only **6 divergences**, demonstrating measurable **context leakage**. |
| **4** | Deterministic Noise Engine (`noise.py`) | Zero-dependency Python stdlib CLI (`<=150` lines, UTF-8) implementing `char_noise` (QWERTY neighbor substitution, deletion, adjacent swap) and `word_noise` (unrelated English substitution) while preserving punctuation and determinism (`--seed 42`). Demonstrated on `t4.txt` at 20% and 40%. |
| **5** | Quantitative Similarity Tool (`judge_tools.py`) | Standalone `# /// script` (`72` lines) declaring `sentence-transformers` (`paraphrase-multilingual-MiniLM-L12-v2`, normalized dot product) and `rapidfuzz` (`1 - distance / max(len)`) returning JSON `{levenshtein_sim, cosine_sim, cosine_dist}`. Syntax-verified; blocked locally by Windows WDAC (see Section 3). |
| **6** | Independent QA Judge (`.claude/agents/judge.md`, `versions/judge.md`) | Strict non-translating judge receiving only `ORIGINAL` and `FINAL` (never intermediate hops), returning pure JSON (`score` 1–5, `meaning_preserved`, `names_ok`, `numbers_ok`, `negation_ok`, `invented`, `cosine_sim`, `levenshtein_sim`, `reason`). Validated on `runs/judge-check/orig.txt` vs `r3.txt` (caught `Dr. Cohen` → `Dr. Kahn` and polarity reversal: `score=1`, `meaning_preserved=false`). |
| **7** | Parallel Evaluation Harness (`run_loop.py`, `loop_helpers.py`) | Multi-backend (`--backend auto|claude|gemini|agy`) 4-worker parallel runner (with automatic 2-worker `t1`/`t2` fallback on HTTP 429/rate limits) executing all 4 texts × 5 noise conditions (`none 0.0`, `char 0.2`, `char 0.4`, `word 0.2`, `word 0.4`; `seed=42`, noise applied strictly before `translator-fr`). Executed 20 Version A loops via `agy` fallback → `runs/log-A.jsonl`, `results/A.csv`. |
| **8** | Noise Sensitivity Visualization (`plot.py`) | Standard-library-only UTF-8 PNG chart generator producing two-panel curves (`Character Noise`, `Word Noise`; `0–40%` vs `0–1` score) while gracefully handling unavailable `cosine_sim`/`levenshtein_sim`. Produced `results/noise-A.png`. |
| **9** | Human Calibration (`results/human-A.csv`) | Stratified 5-row sample across `t1`–`t4` and all five noise conditions scored by a human rater against the LLM judge (`80.0%` exact score agreement, `100.0%` within-1 and `meaning_preserved` agreement, `MAE = 0.20`). |
| **10** | Prompt Iteration — Version B (`versions/B/translator-*.md`) | 8-line fidelity-hardened prompts strictly preserving proper names, numbers, dates, negations, and exact roles/titles while forbidding invention. Executed full 20-loop Version B grid → `runs/log-B.jsonl`, `results/B.csv`, and `results/noise-B.png`. |
| **11** | Executive Documentation & Audit (`README.md`, `PRD.md`) | End-to-end documentation, visual evidence, A vs. B analysis, environment constraints, and 10/90 audit & submission readiness checklist. |

---

## 2. Repository Architecture

| Path | Role | Details |
| :--- | :--- | :--- |
| `texts/t1.txt` – `texts/t4.txt` | Input Corpus | 4 domain-specific English texts (86, 83, 90, 85 words; UTF-8; fictitious entities only). |
| `.claude/agents/translator-{fr,he,en}.md` | Translator Specs | Sub-agent YAML front matter (`tools: Read`, `model: haiku`) + Version A one-line prompts. |
| `.claude/agents/judge.md` | Judge Spec | Independent QA judge definition (`tools: Bash, Read`, `model: sonnet`) enforcing JSON-only rubric output. |
| `versions/A/translator-{fr,he,en}.md` | Prompt Baseline | Body-only Version A translation prompts (1 line each, UTF-8). |
| `versions/B/translator-{fr,he,en}.md` | Prompt Iteration | Body-only Version B fidelity-hardened prompts (8 lines each, UTF-8). |
| `versions/judge.md` | Shared Judge Prompt | Body-only QA rubric prompt used identically across Version A and Version B runs. |
| `noise.py` | Noise Generator | 147 lines, stdlib-only deterministic `char_noise` and `word_noise` CLI. |
| `judge_tools.py` | Local Metrics CLI | 72 lines, inline `# /// script` (`sentence-transformers`, `rapidfuzz`) computing Levenshtein & multilingual cosine metrics. |
| `loop_helpers.py` | Backend & Metric Adapter | Multi-backend (`claude`/`gemini`/`agy`) isolated subprocess invoker, 429 detector, JSON parser, and cached `MetricsRunner`. |
| `run_loop.py` | Evaluation Orchestrator | 148 lines, 4-worker parallel grid runner outputting full JSONL traces and normalized CSV tables. |
| `plot.py` | Chart Generator | Stdlib-only anti-aliased PNG renderer (`--version A|B`) resilient to missing similarity columns. |
| `runs/t1-loop.md` | Isolation Experiment | Full Original → French → Hebrew → Blind English vs. Same-Session English trace for `t1.txt`. |
| `runs/judge-check/` | Judge Validation Fixtures | `orig.txt`, `r1.txt`, `r3.txt` (Dr. Cohen / Dr. Kahn test), and `blocked-note.txt` documenting the WDAC block. |
| `runs/log-A.jsonl`, `runs/log-B.jsonl` | Full Execution Traces | 20 JSONL records per version capturing `original`, `noisy`, `french`, `hebrew`, `final`, `judge` JSON, token counts, and runtime. |
| `results/A.csv`, `results/B.csv` | Aggregated Metrics | 20 rows per version with exact schema: `text,noise,level,cosine_sim,levenshtein_sim,judge_score,meaning_preserved,input_tokens,output_tokens,cost_usd,seconds`. |
| `results/human-A.csv` | Human Calibration Data | 5 stratified human ratings aligned with Version A judge scores and absolute diffs. |
| `results/noise-A.png`, `results/noise-B.png` | Evaluation Charts | Two-panel robustness plots for Version A and Version B. |
| `screenshots/noise-t4-demo.png`, `noise-t4-demo.txt` | Demo Evidence | Captured `noise.py` demonstration output on `texts/t4.txt` (char/word at 20% and 40%). |
| `README.md`, `PRD.md` | Project Documentation | User-facing overview and executive Product Requirements Document. |

### Visual Evidence

![Noise Demo on t4.txt](screenshots/noise-t4-demo.png)

![Version A Noise Robustness](results/noise-A.png)

![Version B Noise Robustness](results/noise-B.png)

---

## 3. Environment Constraints & Workarounds

| Constraint | Observed Failure / Root Cause | Engineered Workaround & Impact |
| :--- | :--- | :--- |
| **Windows Application Control (WDAC / Smart App Control) without WSL** | `uv run judge_tools.py` fails to spawn the script venv launcher (`os error 4551`), and direct Python import fails on PyTorch's native DLL (`ImportError: DLL load failed while importing _C`). WSL is not installed on this workstation (`runs/judge-check/blocked-note.txt`). | 1. Kept `judge_tools.py` committed and syntax-verified (72 lines) for Linux/WSL or non-WDAC hosts.<br>2. Built thread-safe `MetricsRunner` in `loop_helpers.py` to cache the WDAC block after one probe and safely record `cosine_sim`/`levenshtein_sim` as `null` (JSONL) / empty (CSV).<br>3. Implemented `plot.py` with pure Python standard library (zero compiled DLLs) so charts render natively on Windows. |
| **Missing `claude` CLI & Unauthenticated `gemini` CLI** | `shutil.which("claude")` returned `None` (Claude Code CLI not installed); `gemini` CLI failed with auth error code `41` (`Please set an Auth method...`). | Added `--backend auto|claude|gemini|agy` to `run_loop.py` and `loop_helpers.py`. In `auto` mode, preference flows `claude → authenticated gemini → agy`, selecting `agy` while preserving strict per-step isolation (`--output-format json --disable-slash-commands`, no tools, no shared conversation context). |
| **Unavailable USD Cost Telemetry** | `agy --output-format json` reports exact `input_tokens` and `output_tokens` per turn but omits a `cost_usd` field. | `_extract_usage()` safely returns `None` when cost is absent, writing `null` in JSONL and empty string in CSV rather than crashing or fabricating `$0.00`. |
| **Previous `git push` Branch-Delete Error** | Attempting to delete or force-update remote branches against the protected/default `origin/main` ref triggers a remote rejection error (`remote: error: refusing to delete the current branch`). | Standardized all version-control operations on fast-forward commits to `main` (`git push origin main`), never deleting `main` and keeping linear step-by-step commit history. |

---

## 4. Empirical Evaluation Results

### 4.1 Version A vs. Version B Comparison (`n = 20` loops each, `seed = 42`)

| Metric | Version A (`results/A.csv`) | Version B (`results/B.csv`) | Delta (B − A) |
| :--- | :---: | :---: | :---: |
| **Mean `judge_score` (all 20)** | **2.95** | **2.95** | 0.00 |
| **% `meaning_preserved`** | **60.0%** (12 / 20) | **60.0%** (12 / 20) | 0.0 pp |
| Mean `judge_score` — `none 0.0` | 4.75 | 4.75 | 0.00 |
| Mean `judge_score` — `char 0.2` | 4.50 | 4.25 | −0.25 |
| Mean `judge_score` — `char 0.4` | 3.50 | **3.75** | **+0.25** |
| Mean `judge_score` — `word 0.2` | 1.00 | 1.00 | 0.00 |
| Mean `judge_score` — `word 0.4` | 1.00 | 1.00 | 0.00 |
| **Total `input_tokens`** | 865,048 | 847,351 | −17,697 (−2.0%) |
| **Total `output_tokens`** | 89,633 | 99,986 | +10,353 (+11.6%) |
| **Total `seconds` (sum of 20 loops)** | 2,007.77 s | 3,024.68 s | +1,016.91 s (+50.6%) |
| **Wall-Clock Run Time (4 workers)** | ~8m 56s | ~13m 30s | +4m 34s |

**Key Findings:**
- **Noise Asymmetry:** Random word substitution destroys semantic fidelity immediately (`0.95 → 0.20` at both 20% and 40% word noise), whereas character-level typos degrade fidelity gradually (`0.95 → 0.90 → 0.70` in A; `0.95 → 0.85 → 0.75` in B).
- **Prompt Iteration Trade-off (A → B):** Version B improved performance in the hardest recoverable regime (`char 0.4`: `3.50 → 3.75`, raising `t4 char 0.4` from `3` to `4`) and eliminated clean-text role inflation on `t1` (`4 → 5`), at a trade-off of `+11.6%` output tokens and `+50.6%` summed runtime.

### 4.2 Human vs. Judge Calibration (`results/human-A.csv`, `n = 5`)

| Sample | Text | Noise | Level | Human Score | Judge Score | `\|Human − Judge\|` | Human Meaning | Judge Meaning |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | `t1` | `none` | 0.0 | 5 | 4 | 1 | True | True |
| 2 | `t3` | `char` | 0.2 | 5 | 5 | 0 | True | True |
| 3 | `t4` | `char` | 0.4 | 3 | 3 | 0 | True | True |
| 4 | `t2` | `word` | 0.2 | 1 | 1 | 0 | False | False |
| 5 | `t3` | `word` | 0.4 | 1 | 1 | 0 | False | False |

| Calibration Metric | Result |
| :--- | :---: |
| **Exact Score Agreement (`human == judge`)** | **80.0%** (4 / 5) |
| **Within-1 Score Agreement (`\|human − judge\| <= 1`)** | **100.0%** (5 / 5) |
| **`meaning_preserved` Agreement** | **100.0%** (5 / 5) |
| **Mean Absolute Error (`mean \|human − judge\|`)** | **0.20** |

---

## 5. 10/90 Audit & Submission Checklist

### 5.1 10/90 Audit Summary
- **90% Delivered, Reproducible, and Verified:**
  - **Throughput & Reliability:** 40 complete evaluation loops (160 isolated LLM calls: 120 translations + 40 independent QA judgments) executed with **0 unhandled errors** and **0 rate-limit aborts**, totaling `1,712,399` input tokens, `189,619` output tokens, and `5,032.45s` summed loop duration (`~22m 26s` combined wall-clock across 4 workers).
  - **Data Integrity:** All 40 JSONL records (`runs/log-A.jsonl`, `runs/log-B.jsonl`) and 40 CSV rows (`results/A.csv`, `results/B.csv`) are UTF-8 verified with complete intermediate traces (`original`, `noisy`, `french`, `hebrew`, `final`, `judge`).
  - **Judge Validity:** Independent rubric judge achieved `100%` binary meaning agreement and `0.20` MAE against human ratings, and decisively rejected subtle factual corruption (`Dr. Cohen` → `Dr. Kahn` + negation flip).
- **10% Remaining Risks & Follow-Up Actions:**
  1. **Local Embedding/Edit-Distance Coverage:** Run `judge_tools.py` on a non-WDAC host or WSL/Linux environment to populate `cosine_sim` and `levenshtein_sim` alongside `judge_score`.
  2. **USD Spend Visibility:** Re-run with `--backend claude` (once Claude Code CLI is installed) or billing API mapping to populate `cost_usd`.
  3. **Severe Proper-Name Corruption (`char 0.4`):** Even with Version B guardrails, heavily mangled proper names (e.g., `Daniel Okafor` → `ael Ouafro`) remain vulnerable to plausible-name reconstruction; multi-seed testing (`seed != 42`) is recommended.
  4. **Expanded Human Audit:** Extend human calibration from `n = 5` (Version A) to Version B samples to verify whether the judge's minor score shifts (`t2 none 0.0`, `t4 char 0.2`) align with human preference.

### 5.2 Submission Checklist
- [x] Four domain-aligned UTF-8 test texts (`texts/t1.txt`–`t4.txt`, 60–100 words, fictitious names only)
- [x] Sub-agent definitions in `.claude/agents/` (`translator-{fr,he,en}.md`, `judge.md`) and versioned bodies in `versions/{A,B,judge.md}`
- [x] Blind vs. same-session context-leakage comparison saved in `runs/t1-loop.md`
- [x] Deterministic `noise.py` (147 lines, stdlib-only) and clean screenshot `screenshots/noise-t4-demo.png`
- [x] `judge_tools.py` (72 lines, `# /// script`) committed, syntax-verified, and WDAC constraint documented (`runs/judge-check/blocked-note.txt`)
- [x] Independent judge validated on `runs/judge-check/orig.txt` vs `r3.txt`
- [x] Multi-backend `run_loop.py` (148 lines) + `loop_helpers.py` executed across full 20-loop grids for Version A and Version B
- [x] Charts generated via `plot.py`: `results/noise-A.png` and `results/noise-B.png`
- [x] Human calibration completed and stored in `results/human-A.csv`
- [x] Executive `PRD.md` and `README.md` finalized, image links verified, committed, and pushed to `origin main`
