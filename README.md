# context-budget

**Estimate how much of your AI agent's context window is eaten by
instruction files — AGENTS.md, CLAUDE.md, SKILL.md, cursor rules — find
the largest sections, and flag duplicated paragraphs that waste tokens
in every session.**

**估算你的 AI Agent 指令文件（AGENTS.md、CLAUDE.md、SKILL.md、Cursor
规则等）占用了多少上下文窗口，找出最大的章节，并标出在每次会话里都
白白消耗 token 的重复段落。**

[中文说明](README.zh-CN.md) · [English](#quick-start)

Instruction files grow quietly. A rule gets copied from AGENTS.md into
three skills, a section doubles in size, and suddenly every session
starts thousands of tokens in the hole — before you've asked anything.
context-budget gives you a budget report: per-file estimated tokens and
share, the largest sections by heading, exact and near-duplicate
paragraphs across files, and a `--budget` gate you can run in CI.

- Zero dependencies. Python 3.9+, standard library only. Fully offline.
- Scans `AGENTS.md`, `CLAUDE.md`, `.cursor/rules`, and
  `skills/*/SKILL.md` by default; or any files/directories you pass
  (directories are scanned recursively for `*.md`/`*.mdc`).
- Duplicate detection: exact normalized paragraphs, plus near-duplicates
  via token-set Jaccard similarity ≥ 0.9 (CJK text uses character
  bigrams). The near-duplicate comparison is O(n²) and capped at 400
  paragraphs; exact duplicates are always checked for all paragraphs.
- `--json` output and `--strict` exit codes for CI.

## Quick start

```bash
pip install context-budget    # once published to PyPI
# or from source:
git clone https://github.com/Jacksonx01/context-budget.git
cd context-budget && pip install -e .
```

```bash
context-budget scan                     # default files in this repo
context-budget scan examples --budget 8000
context-budget scan AGENTS.md skills/ --budget 8000 --strict   # CI gate
context-budget scan . --json
```

Example output (from `examples/`, which contains a deliberately
duplicated paragraph):

```text
Context budget scan (token counts are heuristic estimates, not a real tokenizer)

 tokens~   share  file
     227   62.7%  examples/AGENTS.md
     135   37.3%  examples/skills/demo/SKILL.md
     362  100.0%  TOTAL (2 files)

Within budget: 362 / 8000 (4.5% used)

Largest sections (top 9):
       67  examples/AGENTS.md  # Rules
       ...

Duplicated paragraphs (~31 tokens wasted per session):
  [exact] ~31 tokens x2  examples/AGENTS.md:13, examples/skills/demo/SKILL.md:13
```

## How tokens are estimated (read this)

Counts are a **heuristic estimate, not a real tokenizer**:

| Text | Estimate |
|---|---|
| CJK characters (Han/Hiragana/Katakana/Hangul) | ≈ 1 token each |
| Latin / alphabetic prose | ≈ chars / 4 |
| Digits, punctuation, code symbols | ≈ chars / 2 (denser) |
| Whitespace | ≈ chars / 8 |

Real tokenizers differ by model. Expect roughly ±20–30% on mixed
instruction files. That's fine for the job this tool does — comparing
files, spotting bloat and duplication, and keeping a total under a
budget — and not fine for exact billing. If you need exact counts for a
specific model, use that model's tokenizer.

## Options

```text
context-budget scan [paths...] [--budget N] [--strict] [--json]
                    [--top N] [--min-dup-chars N]
```

- `--budget N`: warn when the estimated total exceeds N tokens.
- `--strict`: exit 1 when over budget (without it, warning only).
- `--top N`: largest sections to list (default 10).
- `--min-dup-chars N`: minimum normalized paragraph length considered
  for duplicate detection (default 60, so short lines like "run the
  tests" are not flagged).

## Library use

```python
from context_budget import scan_paths, estimate_tokens

report = scan_paths(["AGENTS.md", "skills"])
print(report.total_tokens, report.wasted_tokens)
for dup in report.duplicates:
    print(dup.kind, dup.locations)
```

## Limits

- Estimates, not exact token counts (see above).
- Duplicate detection works on paragraphs; a rule repeated with heavy
  rewording may fall below the 0.9 similarity threshold.
- It reports; it never edits your files. Deciding what to cut is yours.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Real-world instruction files
(anonymized) that the scanner misjudges are the most useful reports.

## License

MIT — see [LICENSE](LICENSE).
