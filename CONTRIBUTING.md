# Contributing

Thanks for helping keep agent context lean.

## Report a misjudgment

The most useful report is a small (anonymized) instruction file where the
scan is wrong: a duplicate it missed, a false duplicate, or a section
split that makes no sense. Include the command you ran and the output.

## Develop

```bash
git clone https://github.com/Jacksonx01/context-budget.git
cd context-budget
pip install -e .
python -m unittest discover -s tests -v
context-budget scan examples --budget 8000
```

No third-party dependencies, and please keep it that way: the standard
library is a feature. Python 3.9+ must keep working.

## Pull requests

- One change per PR, with a test that fails before and passes after.
- Token-estimate changes must update the heuristic table in both READMEs
  and explain the reasoning; estimates stay labeled as estimates.
- Keep CLI flags backward compatible; deprecate before removing.
- Update `CHANGELOG.md` under "Unreleased".
