"""Plot round-trip translation evaluation metrics from results\\<V>.csv to PNG.

Standard library only (UTF-8) so `uv run plot.py` works reliably even when
compiled native extensions are restricted by Windows Application Control.
"""

import argparse
import csv
import math
import struct
import zlib
from collections import defaultdict
from pathlib import Path

# Compact 5x7 ASCII bitmap font (rows from top to bottom, 5 bits wide).
FONT_5X7: dict[str, tuple[str, ...]] = {
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "%": ("11001", "11010", "00100", "01000", "10110", "00110", "00000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    ",": ("00000", "00000", "00000", "00000", "00110", "00100", "01000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "/": ("00001", "00010", "00100", "01000", "10000", "00000", "00000"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "11100"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "a": ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "b": ("10000", "10000", "11110", "10001", "10001", "10001", "11110"),
    "c": ("00000", "00000", "01110", "10000", "10000", "10001", "01110"),
    "d": ("00001", "00001", "01111", "10001", "10001", "10001", "01111"),
    "e": ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    "f": ("00110", "01001", "01000", "11100", "01000", "01000", "01000"),
    "g": ("00000", "00000", "01111", "10001", "01111", "00001", "01110"),
    "h": ("10000", "10000", "11110", "10001", "10001", "10001", "10001"),
    "i": ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    "j": ("00010", "00000", "00110", "00010", "00010", "10010", "01100"),
    "k": ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    "l": ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    "m": ("00000", "00000", "11010", "10101", "10101", "10001", "10001"),
    "n": ("00000", "00000", "11110", "10001", "10001", "10001", "10001"),
    "o": ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    "p": ("00000", "00000", "11110", "10001", "11110", "10000", "10000"),
    "q": ("00000", "00000", "01111", "10001", "01111", "00001", "00001"),
    "r": ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    "s": ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    "t": ("01000", "01000", "11100", "01000", "01000", "01001", "00110"),
    "u": ("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    "v": ("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    "w": ("00000", "00000", "10001", "10001", "10101", "10101", "01010"),
    "x": ("00000", "00000", "10001", "01010", "00100", "01010", "10001"),
    "y": ("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
    "z": ("00000", "00000", "11111", "00010", "00100", "01000", "11111"),
}

Color = tuple[int, int, int]
METRICS: list[tuple[str, str, Color, str]] = [
    ("cosine_sim", "cosine_sim", (37, 99, 235), "square"),
    ("levenshtein_sim", "levenshtein_sim", (22, 163, 74), "diamond"),
    ("judge_norm", "judge_score / 5", (220, 38, 38), "circle"),
]


class Canvas:
    """Minimal anti-aliased RGB canvas with pure-Python PNG export."""

    def __init__(self, width: int, height: int, bg: Color = (255, 255, 255)) -> None:
        self.w, self.h = width, height
        self.buf = bytearray(bytes(bg) * (width * height))

    def blend_pixel(self, x: int, y: int, color: Color, alpha: float) -> None:
        if not (0 <= x < self.w and 0 <= y < self.h) or alpha <= 0.0:
            return
        alpha = min(1.0, alpha)
        idx = (y * self.w + x) * 3
        inv = 1.0 - alpha
        self.buf[idx] = round(self.buf[idx] * inv + color[0] * alpha)
        self.buf[idx + 1] = round(self.buf[idx + 1] * inv + color[1] * alpha)
        self.buf[idx + 2] = round(self.buf[idx + 2] * inv + color[2] * alpha)

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, color: Color) -> None:
        for y in range(max(0, y0), min(self.h, y1)):
            row = y * self.w * 3
            for x in range(max(0, x0), min(self.w, x1)):
                idx = row + x * 3
                self.buf[idx : idx + 3] = bytes(color)

    def stroke_rect(self, x0: int, y0: int, x1: int, y1: int, color: Color, w: int = 1) -> None:
        self.fill_rect(x0, y0, x1, y0 + w, color)
        self.fill_rect(x0, y1 - w, x1, y1, color)
        self.fill_rect(x0, y0, x0 + w, y1, color)
        self.fill_rect(x1 - w, y0, x1, y1, color)

    def line(self, x0: float, y0: float, x1: float, y1: float, color: Color, width: float = 2.0, dashed: bool = False) -> None:
        dx, dy = x1 - x0, y1 - y0
        seg_len = math.hypot(dx, dy)
        if seg_len == 0:
            return
        pad = int(math.ceil(width)) + 2
        min_x, max_x = max(0, int(min(x0, x1)) - pad), min(self.w - 1, int(max(x0, x1)) + pad)
        min_y, max_y = max(0, int(min(y0, y1)) - pad), min(self.h - 1, int(max(y0, y1)) + pad)
        half = width / 2.0
        seg_len2 = dx * dx + dy * dy
        for py in range(min_y, max_y + 1):
            for px in range(min_x, max_x + 1):
                t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / seg_len2))
                if dashed and int((t * seg_len) // 6) % 2 == 1:
                    continue
                dist = math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))
                if dist <= half + 1.0:
                    self.blend_pixel(px, py, color, max(0.0, min(1.0, half + 0.5 - dist)))

    def marker(self, cx: float, cy: float, kind: str, color: Color, radius: float = 6.0) -> None:
        r = int(math.ceil(radius)) + 3
        for py in range(max(0, int(cy) - r), min(self.h, int(cy) + r + 1)):
            for px in range(max(0, int(cx) - r), min(self.w, int(cx) + r + 1)):
                dx, dy = abs(px - cx), abs(py - cy)
                if kind == "square":
                    d = max(dx, dy)
                elif kind == "diamond":
                    d = (dx + dy) * 0.78
                else:
                    d = math.hypot(dx, dy)
                if d <= radius + 2.0:
                    self.blend_pixel(px, py, (255, 255, 255), max(0.0, min(1.0, radius + 1.8 - d)))
                if d <= radius + 0.6:
                    self.blend_pixel(px, py, color, max(0.0, min(1.0, radius + 0.4 - d)))

    def text_width(self, text: str, scale: int = 2) -> int:
        return max(0, len(text) * 6 * scale - scale)

    def draw_text(self, x: int, y: int, text: str, color: Color, scale: int = 2, align: str = "left") -> None:
        tw = self.text_width(text, scale)
        if align == "center":
            x -= tw // 2
        elif align == "right":
            x -= tw
        for idx, ch in enumerate(text):
            glyph = FONT_5X7.get(ch, FONT_5X7.get(ch.upper(), FONT_5X7[" "]))
            gx = x + idx * 6 * scale
            for r, row in enumerate(glyph):
                for c, bit in enumerate(row):
                    if bit == "1":
                        self.fill_rect(gx + c * scale, y + r * scale, gx + (c + 1) * scale, y + (r + 1) * scale, color)

    def draw_text_vertical(self, cx: int, cy: int, text: str, color: Color, scale: int = 2) -> None:
        tw, th = self.text_width(text, scale), 7 * scale
        start_y = cy + tw // 2
        start_x = cx - th // 2
        for idx, ch in enumerate(text):
            glyph = FONT_5X7.get(ch, FONT_5X7.get(ch.upper(), FONT_5X7[" "]))
            offset = idx * 6 * scale
            for r, row in enumerate(glyph):
                for c, bit in enumerate(row):
                    if bit == "1":
                        px = start_x + r * scale
                        py = start_y - (offset + c * scale) - scale
                        self.fill_rect(px, py, px + scale, py + scale, color)

    def save_png(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw.extend(self.buf[y * stride : (y + 1) * stride])

        def chunk(tag: bytes, payload: bytes) -> bytes:
            return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
        path.write_bytes(png)


def _to_float(val: str | None) -> float | None:
    if val is None or val.strip() == "":
        return None
    try:
        return float(val)
    except ValueError:
        return None


def load_series(csv_path: Path) -> dict[str, dict[str, list[tuple[int, float]]]]:
    """Aggregate mean metric values over texts for char and word noise panels."""
    buckets: dict[tuple[str, int, str], list[float]] = defaultdict(list)
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            noise = row["noise"].strip().lower()
            pct = round(float(row["level"]) * 100)
            panels = ("char", "word") if noise == "none" else (noise,)
            cos = _to_float(row.get("cosine_sim"))
            lev = _to_float(row.get("levenshtein_sim"))
            j = _to_float(row.get("judge_score"))
            j_norm = j / 5.0 if j is not None else None
            for panel in panels:
                for key, val in (("cosine_sim", cos), ("levenshtein_sim", lev), ("judge_norm", j_norm)):
                    if val is not None:
                        buckets[(panel, pct, key)].append(val)

    out: dict[str, dict[str, list[tuple[int, float]]]] = {"char": {}, "word": {}}
    for panel in ("char", "word"):
        for key, _, _, _ in METRICS:
            pts = []
            for pct in (0, 20, 40):
                vals = buckets.get((panel, pct, key))
                if vals:
                    pts.append((pct, sum(vals) / len(vals)))
            if pts:
                out[panel][key] = pts
    return out


def draw_chart(series: dict[str, dict[str, list[tuple[int, float]]]], out_path: Path, title: str) -> None:
    c = Canvas(1200, 560, (255, 255, 255))
    ink, muted, grid = (24, 24, 27), (100, 116, 139), (226, 232, 240)
    c.draw_text(600, 22, title, ink, scale=3, align="center")

    panels = [("char", "Character Noise", 110, 540), ("word", "Word Noise", 660, 1090)]
    top, bottom = 100, 405

    for panel_key, panel_title, left, right in panels:
        c.fill_rect(left, top, right, bottom, (250, 251, 252))
        c.draw_text((left + right) // 2, top - 30, panel_title, ink, scale=2, align="center")

        for step in range(6):
            yv = step * 0.2
            py = round(bottom - yv * (bottom - top))
            c.line(left, py, right, py, grid, width=1.2, dashed=(step not in (0, 5)))
            c.draw_text(left - 12, py - 7, f"{yv:.1f}", muted, scale=2, align="right")

        for pct in (0, 20, 40):
            px = round(left + (pct / 40.0) * (right - left))
            c.line(px, top, px, bottom, grid, width=1.2, dashed=(pct not in (0, 40)))
            c.draw_text(px, bottom + 14, f"{pct}%", muted, scale=2, align="center")

        c.stroke_rect(left, top, right, bottom, (71, 85, 105), w=2)
        c.draw_text((left + right) // 2, bottom + 42, "Noise Level (%)", ink, scale=2, align="center")
        c.draw_text_vertical(left - 66, (top + bottom) // 2, "Score (0-1)", ink, scale=2)

        for key, _, color, shape in METRICS:
            pts = series[panel_key].get(key, [])
            coords = [(left + (pct / 40.0) * (right - left), bottom - val * (bottom - top), val) for pct, val in pts]
            for (x0, y0, _), (x1, y1, _) in zip(coords, coords[1:]):
                c.line(x0, y0, x1, y1, color, width=3.2)
            for idx, (px, py, val) in enumerate(coords):
                c.marker(px, py, shape, color, radius=6.5)
                if idx == 0:
                    steep = len(coords) > 1 and (coords[1][1] - py) > 50
                    lbl_x, lbl_y, align = int(px) + 14, int(py) + (-6 if steep else 14), "left"
                elif idx == len(coords) - 1:
                    lbl_x, lbl_y, align = int(px) - 8, int(py) + 14, "right"
                else:
                    lbl_x, lbl_y, align = int(px), int(py) + 16, "center"
                c.draw_text(lbl_x, lbl_y, f"{val:.2f}", color, scale=2, align=align)

    # Legend bar along the bottom.
    lx0, ly0, lx1, ly1 = 110, 478, 1090, 536
    c.fill_rect(lx0, ly0, lx1, ly1, (248, 250, 252))
    c.stroke_rect(lx0, ly0, lx1, ly1, (203, 213, 225), w=1)
    available = {k for p in ("char", "word") for k in series[p]}
    legend_xs = (140, 455, 815)
    for i, (key, label, color, shape) in enumerate(METRICS):
        bx = legend_xs[i]
        by = (ly0 + ly1) // 2
        present = key in available
        draw_col = color if present else (160, 174, 192)
        c.line(bx, by, bx + 36, by, draw_col, width=3.0, dashed=not present)
        c.marker(bx + 18, by, shape, draw_col, radius=5.5)
        text = label if present else f"{label} (N/A)"
        c.draw_text(bx + 48, by - 7, text, ink if present else muted, scale=2)

    c.save_png(out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot translation noise sensitivity chart.")
    parser.add_argument("--version", choices=("A", "B"), default="A")
    parser.add_argument("--input", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--title", default=None)
    args = parser.parse_args()

    in_path = args.input or Path("results") / f"{args.version}.csv"
    out_path = args.output or Path("results") / f"noise-{args.version}.png"
    title = args.title or f"Noise Robustness - Version {args.version} (Mean over t1-t4)"

    series = load_series(in_path)
    draw_chart(series, out_path, title)
    print(f"Wrote {out_path}")
    for panel in ("char", "word"):
        print(f"  {panel}: {series[panel]}")


if __name__ == "__main__":
    main()
