"""Backend adapters (claude/gemini/agy), local metrics runner, and noise helpers."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

import noise

RATE_LIMIT_RE = re.compile(r"\b429\b|rate[_ ]?limit|overloaded|quota", re.IGNORECASE)
BACKEND_ORDER = ("claude", "gemini", "agy")


class RateLimitError(RuntimeError):
    """Raised when a backend reports HTTP 429, rate limiting, or quota exhaustion."""


def _gemini_has_auth() -> bool:
    if any(os.environ.get(k) for k in ("GEMINI_API_KEY", "GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_GENAI_USE_GCA")):
        return True
    settings = Path.home() / ".gemini" / "settings.json"
    if not settings.exists():
        return False
    try:
        data = json.loads(settings.read_text(encoding="utf-8"))
        auth = (data.get("security") or {}).get("auth") or {}
        return bool(data.get("selectedAuthType") or auth.get("selectedType"))
    except Exception:
        return False


def resolve_backend(choice: str) -> tuple[str, str]:
    """Return (backend_name, executable_path) for auto|claude|gemini|agy."""
    candidates = BACKEND_ORDER if choice == "auto" else (choice,)
    for name in candidates:
        exe = shutil.which(name)
        if not exe:
            continue
        if choice == "auto" and name == "gemini" and not _gemini_has_auth():
            continue
        return name, exe
    raise FileNotFoundError(f"No usable CLI backend found for --backend {choice}.")


def apply_noise(text: str, noise_type: str, level: float, seed: int) -> str:
    if noise_type == "none" or level == 0.0:
        return text
    if noise_type == "char":
        return noise.char_noise(text, level, seed)
    if noise_type == "word":
        return noise.word_noise(text, level, seed)
    raise ValueError(f"Unsupported noise type: {noise_type}")


def _extract_json(raw: str) -> dict:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.S)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise


def parse_judge_json(raw: str) -> dict:
    return _extract_json(raw)


def _extract_usage(data: dict) -> tuple[int, int, float | None]:
    usage = data.get("usage") or {}
    in_tok = (
        int(usage.get("input_tokens") or 0)
        + int(usage.get("cache_creation_input_tokens") or 0)
        + int(usage.get("cache_read_input_tokens") or 0)
    )
    out_tok = int(usage.get("output_tokens") or 0)
    if not in_tok and not out_tok and isinstance(data.get("stats"), dict):
        for info in (data["stats"].get("models") or {}).values():
            toks = (info or {}).get("tokens") or {}
            in_tok += int(toks.get("prompt") or toks.get("input") or 0)
            out_tok += int(toks.get("candidates") or toks.get("output") or 0)
    raw_cost = data.get("total_cost_usd", data.get("cost_usd"))
    cost = float(raw_cost) if raw_cost is not None else None
    return in_tok, out_tok, cost


def call_llm(
    backend: str, exe: str, role: str, system_prompt: str, text: str
) -> tuple[str, int, int, float | None]:
    """Run one isolated non-interactive call via claude, gemini, or agy."""
    if backend == "claude":
        model = "sonnet" if role == "judge" else "haiku"
        cmd = [exe, "-p", "--model", model, "--system-prompt", system_prompt, "--output-format", "json"]
        stdin_text = text
    elif backend == "gemini":
        prompt = f"{system_prompt}\n\nDo not use tools or read files. Process ONLY the stdin text."
        cmd = [exe, "-p", prompt, "-o", "json"]
        stdin_text = text
    elif backend == "agy":
        effort = "medium" if role == "judge" else "low"
        full_prompt = (
            f"{system_prompt}\n\n"
            "Do NOT use any tools or read any files. Process ONLY the text below:\n\n"
            f"{text}"
        )
        cmd = [exe, "--output-format", "json", "--disable-slash-commands", "--effort", effort, f"-p={full_prompt}"]
        stdin_text = None
    else:
        raise ValueError(f"Unsupported backend: {backend}")

    proc = subprocess.run(
        cmd, input=stdin_text, text=True, encoding="utf-8", capture_output=True, check=False
    )
    combined = f"{proc.stderr}\n{proc.stdout}"
    if RATE_LIMIT_RE.search(combined) and proc.returncode != 0:
        raise RateLimitError(f"Rate limited by {backend}: {combined.strip()[:240]}")
    if proc.returncode != 0:
        raise RuntimeError(f"{backend} failed (code {proc.returncode}): {combined.strip()[:240]}")

    data = _extract_json(proc.stdout)
    if data.get("is_error") or data.get("error") or data.get("status") not in (None, "SUCCESS"):
        msg = str(data.get("error") or data.get("result") or data.get("response") or data)
        if RATE_LIMIT_RE.search(msg):
            raise RateLimitError(msg)
        raise RuntimeError(f"{backend} error: {msg}")

    reply = str(data.get("result") if "result" in data else data.get("response", "")).strip()
    in_tok, out_tok, cost = _extract_usage(data)
    return reply, in_tok, out_tok, cost


class MetricsRunner:
    """Runs uv run judge_tools.py and caches unavailability if blocked by policy."""

    def __init__(self, script_path: Path = Path("judge_tools.py")) -> None:
        self.script_path = script_path
        self.uv_bin = shutil.which("uv")
        self._lock = threading.Lock()
        self._blocked = not bool(self.uv_bin and script_path.exists())

    def compute(self, orig_path: Path, final_text: str) -> tuple[float | None, float | None]:
        with self._lock:
            if self._blocked:
                return None, None
            tmp_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".txt", delete=False) as tmp:
                    tmp.write(final_text)
                    tmp_path = Path(tmp.name)
                proc = subprocess.run(
                    [self.uv_bin, "run", str(self.script_path), str(orig_path), str(tmp_path)],
                    text=True, encoding="utf-8", capture_output=True, timeout=60, check=False,
                )
                if proc.returncode != 0:
                    self._blocked = True
                    return None, None
                data = json.loads(proc.stdout)
                return data.get("cosine_sim"), data.get("levenshtein_sim")
            except Exception:
                self._blocked = True
                return None, None
            finally:
                if tmp_path and tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)
