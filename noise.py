"""Deterministic character-level and word-level text noise generator."""

import argparse
import random
import re
import sys
from pathlib import Path

NEIGHBORS = {
    "q": "wa", "w": "qesa", "e": "wrds", "r": "etfd", "t": "rygf",
    "y": "tuhg", "u": "yijh", "i": "uokj", "o": "iplk", "p": "ol",
    "a": "qwsz", "s": "qwedxza", "d": "werfcxs", "f": "ertgvcd",
    "g": "rtyhbvf", "h": "tyujnbg", "j": "yuikmnh", "k": "uiolmj",
    "l": "iopk", "z": "asx", "x": "zsdc", "c": "xdfv", "v": "cfgb",
    "b": "vghn", "n": "bhjm", "m": "njk",
}

UNRELATED_WORDS = (
    "accordion", "albatross", "apricot", "avocado", "badger", "balloon",
    "bamboo", "banana", "blanket", "broccoli", "butterfly", "cactus",
    "candle", "caramel", "carousel", "celery", "cheetah", "chimney",
    "cinnamon", "compass", "cricket", "cucumber", "daffodil", "dolphin",
    "doughnut", "emerald", "feather", "flamingo", "fountain", "glacier",
    "hammock", "hedgehog", "hibiscus", "icicle", "iguana", "jasmine",
    "kangaroo", "kayak", "kettle", "lantern", "lavender", "lemonade",
    "lighthouse", "lobster", "mango", "marble", "meadow", "mitten",
    "muffin", "mushroom", "narwhal", "nectarine", "oatmeal", "octopus",
    "orchard", "origami", "otter", "pancake", "papaya", "pebble",
    "pelican", "penguin", "pepper", "picnic", "pillow", "pineapple",
    "pistachio", "popcorn", "pretzel", "pumpkin", "quartz", "raccoon",
    "radish", "rainbow", "raspberry", "sailboat", "sandcastle", "sardine",
    "seashell", "sparrow", "spinach", "squirrel", "strawberry", "sunflower",
    "tambourine", "teapot", "thistle", "tortoise", "trombone", "tulip",
    "turnip", "umbrella", "velvet", "violin", "walnut", "watermelon",
    "whistle", "willow", "windmill", "xylophone", "yoghurt", "zeppelin",
)

WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def _check_level(level: float) -> None:
    if not 0.0 <= level <= 1.0:
        raise ValueError(f"level must be between 0.0 and 1.0, got {level}")


def char_noise(text: str, level: float, seed: int = 0) -> str:
    """Apply replace/delete/swap noise to a fraction `level` of letters."""
    _check_level(level)
    letter_idx = [i for i, ch in enumerate(text) if ch.isalpha()]
    k = round(len(letter_idx) * level)
    if k == 0:
        return text

    rng = random.Random(seed)
    selected = set(rng.sample(letter_idx, k))
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if i not in selected:
            out.append(ch)
            i += 1
            continue
        ops = ["delete"]
        if ch.lower() in NEIGHBORS:
            ops.append("replace")
        if i + 1 < n and text[i + 1].isalpha():
            ops.append("swap")
        op = rng.choice(ops)
        if op == "replace":
            rep = rng.choice(NEIGHBORS[ch.lower()])
            out.append(rep.upper() if ch.isupper() else rep)
            i += 1
        elif op == "delete":
            i += 1
        else:
            out.append(text[i + 1])
            out.append(ch)
            i += 2
    return "".join(out)


def word_noise(text: str, level: float, seed: int = 0) -> str:
    """Replace a fraction `level` of words with random unrelated English words."""
    _check_level(level)
    tokens = WORD_RE.split(text)
    words = WORD_RE.findall(text)
    if not words:
        return text

    k = round(len(words) * level)
    if k == 0:
        return text

    rng = random.Random(seed)
    selected = set(rng.sample(range(len(words)), k))
    out: list[str] = []
    for idx, word in enumerate(words):
        out.append(tokens[idx])
        if idx in selected:
            rep = rng.choice(UNRELATED_WORDS)
            while rep.lower() == word.lower():
                rep = rng.choice(UNRELATED_WORDS)
            if word.isupper() and len(word) > 1:
                rep = rep.upper()
            elif word[0].isupper():
                rep = rep.capitalize()
            out.append(rep)
        else:
            out.append(word)
    out.append(tokens[-1])
    return "".join(out)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Inject char or word noise.")
    parser.add_argument("file", type=Path, help="Input UTF-8 text file")
    parser.add_argument(
        "--type", nargs="+", choices=("char", "word"), required=True,
        help="Noise type(s): char and/or word",
    )
    parser.add_argument(
        "--level", nargs="+", type=float, default=[0.2],
        help="Noise fraction(s) in [0.0, 1.0] (default: 0.2)",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    text = args.file.read_text(encoding="utf-8")
    funcs = {"char": char_noise, "word": word_noise}
    multi = len(args.type) > 1 or len(args.level) > 1

    for noise_type in args.type:
        for lvl in args.level:
            noisy = funcs[noise_type](text, lvl, args.seed)
            if multi:
                pct = round(lvl * 100)
                print(f"=== {noise_type} {pct}% (level={lvl}, seed={args.seed}) ===")
            print(noisy.rstrip("\n"))
            if multi:
                print()


if __name__ == "__main__":
    main()
