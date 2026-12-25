"""Normalisation, the symbol-preserving tokenizer, the phrase trie and stemming (spec §6.1–§6.3, §6.7)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

import snowballstemmer

_STEMMER = snowballstemmer.stemmer("english")

TOKEN_RE = re.compile(r"(?<![a-z0-9])\.[a-z][a-z0-9]*|[a-z0-9]+(?:[.'][a-z0-9]+)*[+#]*")
_NUMERIC = re.compile(r"^\d+(\.\d+)+$")
_ZERO_WIDTH = "\u200b\u200c\u200d\ufeff\u00ad"

STOPWORDS = frozenset("""a an the and or but if then else for of in on at to from by with without into onto over under
as is are was were be been being am do does did have has had having this that these those it its their our your his
her they them we you he she i me my not no nor so than too very can will just should would could may might must shall
about above after again against all any both each few more most other some such only own same up down out off further
here there when where why how what which who whom while during before between through per via etc
experience ability strong excellent good work working team role responsibilities requirements including years
knowledge understanding skills candidate company looking join opportunity benefits equal employer
""".split())


def normalize(text: str) -> str:
    """Spec §6.1: NFKC, straight quotes, plain hyphens, de-hyphenate line breaks, collapse spaces."""
    text = unicodedata.normalize("NFKC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = text.translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0xA0: " ",
                           0x2013: "-", 0x2014: "-", **{ord(c): None for c in _ZERO_WIDTH}})
    text = re.sub(r"([a-z])-\n([a-z])", r"\1\2", text)
    return re.sub(r"[ \t]+", " ", text)


@dataclass(frozen=True)
class Tok:
    text: str
    start: int
    end: int


def tokenize(text: str, protected: frozenset[str] = frozenset()) -> list[Tok]:
    """Tokenise case-folded text. `c++`, `c#`, `.net` and protected dotted tokens stay whole."""
    low = text.lower()
    out: list[Tok] = []
    for m in TOKEN_RE.finditer(low):
        tok = m.group()
        if ("." in tok[1:] or "'" in tok) and tok not in protected and not _NUMERIC.match(tok):
            pos = m.start()
            for part in re.finditer(r"\.?[a-z0-9]+[+#]*", tok):
                piece = part.group()
                if piece.startswith(".") and (part.start() > 0):
                    piece, off = piece[1:], 1
                else:
                    off = 0
                if piece:
                    out.append(Tok(piece, pos + part.start() + off, pos + part.end()))
        else:
            out.append(Tok(tok, m.start(), m.end()))
    return out


def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9+#.'/&-]*", text)


@lru_cache(maxsize=50000)
def stem(word: str) -> str:
    return _STEMMER.stemWord(word.lower())


class Trie:
    """Token-level longest-match trie (spec §6.3)."""

    def __init__(self) -> None:
        self.root: dict = {}

    def add(self, tokens: list[str], payload) -> None:
        if not tokens:
            return
        node = self.root
        for t in tokens:
            node = node.setdefault(t, {})
        node.setdefault("\0", payload)

    def scan(self, toks: list[Tok]) -> list[tuple[int, int, object]]:
        """Return (first_token_index, end_token_index_exclusive, payload) for each longest match."""
        out, i, n = [], 0, len(toks)
        while i < n:
            node, j, best = self.root, i, None
            while j < n and toks[j].text in node:
                node = node[toks[j].text]
                j += 1
                if "\0" in node:
                    best = (j, node["\0"])
            if best:
                out.append((i, best[0], best[1]))
                i = best[0]
            else:
                i += 1
        return out

    def match_at(self, toks: list[Tok], i: int):
        node, j, best = self.root, i, None
        while j < len(toks) and toks[j].text in node:
            node = node[toks[j].text]
            j += 1
            if "\0" in node:
                best = (j, node["\0"])
        return best


def norm_heading(text: str) -> str:
    """Heading normalisation (spec §4.6)."""
    t = unicodedata.normalize("NFKC", text).casefold().replace("&", " and ")
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    n = len(re.findall(r"[aeiouy]+", w))
    if n > 1 and w.endswith("e") and not w.endswith("le"):
        n -= 1
    return max(n, 1)


def clip(text: str, n: int = 200) -> str:
    text = text.strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"
