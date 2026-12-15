"""Core logic for context-budget.

Estimates how much of an AI agent's context window is consumed by
instruction files (AGENTS.md, CLAUDE.md, SKILL.md, cursor rules, ...),
finds the largest sections, and flags duplicated paragraphs that waste
tokens in every session.

Token counts are a documented heuristic estimate, NOT a real tokenizer:
  * CJK characters (Han, Hiragana, Katakana, Hangul)  ~= 1 token each
  * Latin / other alphabetic text                     ~= chars / 4
  * digits and code/punctuation-dense text            ~= chars / 2
    (numbers and symbols tokenize more densely than prose)
  * whitespace                                        ~= chars / 8
Real tokenizers vary by model; treat results as a budgeting estimate
(typically within ~20-30% for mixed instruction files), useful for
comparing files and spotting bloat, not for exact billing.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "FileReport",
    "Section",
    "DuplicateGroup",
    "ScanReport",
    "estimate_tokens",
    "split_sections",
    "collect_files",
    "scan_paths",
    "DEFAULT_CANDIDATES",
]

DEFAULT_CANDIDATES = ("AGENTS.md", "CLAUDE.md", ".cursor/rules")

# Cap for the O(n^2) near-duplicate comparison. Paragraphs beyond this
# many are still checked for exact duplicates, just not near-duplicates.
MAX_NEAR_DUP_PARAGRAPHS = 400

_CJK_RANGES = (
    (0x4E00, 0x9FFF),   # CJK Unified Ideographs
    (0x3400, 0x4DBF),   # Extension A
    (0x3040, 0x30FF),   # Hiragana + Katakana
    (0xAC00, 0xD7AF),   # Hangul syllables
    (0xF900, 0xFAFF),   # Compatibility ideographs
)


def _is_cjk(ch: str) -> bool:
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in _CJK_RANGES)


def estimate_tokens(text: str) -> int:
    """Heuristic token estimate (see module docstring)."""
    total = 0.0
    for ch in text:
        if _is_cjk(ch):
            total += 1.0
        elif ch.isspace():
            total += 0.125
        elif ch.isdigit() or not ch.isalnum():
            # digits, punctuation, code symbols: denser tokenization
            total += 0.5
        else:
            total += 0.25
    return int(round(total))


@dataclass
class Section:
    file: str
    heading: str
    tokens: int
    chars: int


@dataclass
class Paragraph:
    file: str
    line: int          # 1-based line where the paragraph starts
    text: str          # normalized text
    tokens: int


@dataclass
class DuplicateGroup:
    kind: str                      # "exact" or "near"
    similarity: float              # 1.0 for exact
    tokens: int                    # tokens of one copy
    wasted_tokens: int             # tokens * (copies - 1)
    locations: list[tuple[str, int]] = field(default_factory=list)
    preview: str = ""


@dataclass
class FileReport:
    path: str
    tokens: int
    chars: int
    lines: int
    sections: list[Section] = field(default_factory=list)


@dataclass
class ScanReport:
    files: list[FileReport] = field(default_factory=list)
    total_tokens: int = 0
    duplicates: list[DuplicateGroup] = field(default_factory=list)
    near_dup_truncated: bool = False

    @property
    def wasted_tokens(self) -> int:
        return sum(d.wasted_tokens for d in self.duplicates)


_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def split_sections(path: str, text: str) -> list[Section]:
    """Split markdown into sections by ATX heading.

    Content before the first heading is the "(preamble)" section.
    Headings inside fenced code blocks are ignored.
    """
    sections: list[Section] = []
    heading = "(preamble)"
    buf: list[str] = []
    in_fence = False

    def flush() -> None:
        body = "\n".join(buf)
        if body.strip():
            sections.append(Section(path, heading,
                                    estimate_tokens(body), len(body)))

    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else _HEADING_RE.match(line)
        if m:
            flush()
            heading = m.group(2) or "(untitled)"
            buf = [line]
        else:
            buf.append(line)
    flush()
    return sections


def _normalize(text: str) -> str:
    """Normalize a paragraph for duplicate comparison."""
    text = text.lower()
    text = re.sub(r"[`*_>#\[\]()]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" .-•·\t")


def _paragraphs(path: str, text: str, min_chars: int) -> list[Paragraph]:
    paras: list[Paragraph] = []
    lines = text.splitlines()
    buf: list[str] = []
    start = 1
    in_fence = False

    def flush() -> None:
        if not buf:
            return
        raw = " ".join(s.strip() for s in buf)
        norm = _normalize(raw)
        if len(norm) >= min_chars and not _HEADING_RE.match(buf[0].strip()):
            paras.append(Paragraph(path, start, norm, estimate_tokens(raw)))

    for i, line in enumerate(lines, 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            flush(); buf = []
            continue
        if in_fence:
            continue
        if not line.strip():
            flush(); buf = []
            continue
        if _HEADING_RE.match(line.strip()):
            flush(); buf = [line]; start = i
            flush(); buf = []
            continue
        if not buf:
            start = i
        buf.append(line)
    flush()
    return paras


def _word_set(text: str) -> set[str]:
    words = set(re.findall(r"[a-z0-9]+", text))
    # CJK: character bigrams act as tokens for similarity purposes
    cjk = [c for c in text if _is_cjk(c)]
    words.update("".join(pair) for pair in zip(cjk, cjk[1:]))
    if len(cjk) == 1:
        words.add(cjk[0])
    return words


def find_duplicates(paragraphs: list[Paragraph],
                    near_threshold: float = 0.9) -> tuple[list[DuplicateGroup], bool]:
    """Exact normalized duplicates + near-duplicates (Jaccard >= threshold).

    Near-duplicate comparison is O(n^2); it is capped at
    MAX_NEAR_DUP_PARAGRAPHS paragraphs and reports truncation.
    """
    groups: list[DuplicateGroup] = []

    by_text: dict[str, list[Paragraph]] = {}
    for p in paragraphs:
        by_text.setdefault(p.text, []).append(p)
    exact_texts = set()
    for text, copies in by_text.items():
        if len(copies) > 1:
            exact_texts.add(text)
            groups.append(DuplicateGroup(
                kind="exact", similarity=1.0,
                tokens=copies[0].tokens,
                wasted_tokens=copies[0].tokens * (len(copies) - 1),
                locations=[(c.file, c.line) for c in copies],
                preview=text[:100],
            ))

    # Near duplicates among unique paragraphs not already exact-grouped.
    uniq: list[Paragraph] = []
    seen: set[str] = set()
    for p in paragraphs:
        if p.text not in seen and p.text not in exact_texts:
            seen.add(p.text)
            uniq.append(p)
    truncated = len(uniq) > MAX_NEAR_DUP_PARAGRAPHS
    uniq = uniq[:MAX_NEAR_DUP_PARAGRAPHS]
    sets = [_word_set(p.text) for p in uniq]
    used: set[int] = set()
    for i in range(len(uniq)):
        if i in used or not sets[i]:
            continue
        cluster = [i]
        best = 0.0
        for j in range(i + 1, len(uniq)):
            if j in used or not sets[j]:
                continue
            union = sets[i] | sets[j]
            if not union:
                continue
            sim = len(sets[i] & sets[j]) / len(union)
            if sim >= near_threshold:
                cluster.append(j)
                best = max(best, sim)
        if len(cluster) > 1:
            used.update(cluster)
            copies = [uniq[k] for k in cluster]
            groups.append(DuplicateGroup(
                kind="near", similarity=round(best, 3),
                tokens=copies[0].tokens,
                wasted_tokens=copies[0].tokens * (len(copies) - 1),
                locations=[(c.file, c.line) for c in copies],
                preview=copies[0].text[:100],
            ))

    groups.sort(key=lambda g: g.wasted_tokens, reverse=True)
    return groups, truncated


def collect_files(paths: list[str]) -> list[Path]:
    """Resolve CLI paths to files.

    With no paths: AGENTS.md, CLAUDE.md, .cursor/rules (file or dir),
    and skills/*/SKILL.md under the current directory, if present.
    Directories are scanned recursively for *.md (and *.mdc).
    """
    found: list[Path] = []
    seen: set[Path] = set()

    def add(p: Path) -> None:
        rp = p.resolve()
        if rp not in seen and p.is_file():
            seen.add(rp)
            found.append(p)

    def add_dir(d: Path) -> None:
        for root, dirs, files in os.walk(d):
            dirs[:] = [x for x in dirs if x not in (".git", "node_modules")]
            for name in sorted(files):
                if name.lower().endswith((".md", ".mdc")):
                    add(Path(root) / name)

    if not paths:
        for cand in DEFAULT_CANDIDATES:
            p = Path(cand)
            if p.is_dir():
                add_dir(p)
            elif p.is_file():
                add(p)
        for skill in sorted(Path("skills").glob("*/SKILL.md")):
            add(skill)
        return found

    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            add_dir(p)
        elif p.is_file():
            add(p)
        else:
            raise FileNotFoundError(raw)
    return found


def scan_paths(paths: list[str], min_dup_chars: int = 60,
               near_threshold: float = 0.9) -> ScanReport:
    files = collect_files(paths)
    report = ScanReport()
    all_paras: list[Paragraph] = []
    for p in files:
        text = p.read_text(encoding="utf-8", errors="replace")
        fr = FileReport(
            path=str(p),
            tokens=estimate_tokens(text),
            chars=len(text),
            lines=text.count("\n") + (1 if text and not text.endswith("\n") else 0),
            sections=split_sections(str(p), text),
        )
        report.files.append(fr)
        report.total_tokens += fr.tokens
        all_paras.extend(_paragraphs(str(p), text, min_dup_chars))
    report.files.sort(key=lambda f: f.tokens, reverse=True)
    report.duplicates, report.near_dup_truncated = find_duplicates(
        all_paras, near_threshold)
    return report
