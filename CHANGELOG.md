# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-15

### Added

- `context-budget scan`: per-file estimated token counts and share for
  agent instruction files (defaults: `AGENTS.md`, `CLAUDE.md`,
  `.cursor/rules`, `skills/*/SKILL.md`; or any files/directories).
- Largest-sections report split by markdown heading.
- Duplicate paragraph detection across files: exact normalized matches
  plus near-duplicates (token-set Jaccard ≥ 0.9, CJK character bigrams),
  with wasted-token estimates and file:line locations.
- `--budget` / `--strict` gate for CI, `--json` report, `--top`,
  `--min-dup-chars`.
- Documented heuristic token estimator (CJK ≈ 1/char, Latin ≈ chars/4,
  digits/code ≈ chars/2) — an estimate, not a tokenizer.
- English and Chinese READMEs, examples, zero-dependency test suite.
