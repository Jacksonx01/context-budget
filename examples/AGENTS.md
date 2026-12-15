# AGENTS.md

Guidance for AI coding agents working in this example repository.

## Project overview

This is a small example project used to demonstrate context-budget.
It exists so you can see a realistic scan report without pointing the
tool at your own files first.

## Rules

Always run the full test suite before committing, and never commit
directly to the main branch without a reviewed pull request first.

Keep changes small and focused: one logical change per commit, with a
message that explains why the change was made, not just what changed.

## Communication

回复用户时先说结论，再说依据；数字要标明是实测还是估算，不要把推测
写成事实。涉及发送、发布、删除这类不可逆操作，必须先得到用户确认。

## Testing

Run `python -m unittest discover -s tests` and make sure everything
passes before you report a task as done.
