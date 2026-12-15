# context-budget

**估算你的 AI Agent 指令文件（AGENTS.md、CLAUDE.md、SKILL.md、Cursor
规则等）占用了多少上下文窗口，找出最大的章节，并标出在每次会话里都
白白消耗 token 的重复段落。**

**Estimate how much of your AI agent's context window is eaten by
instruction files — AGENTS.md, CLAUDE.md, SKILL.md, cursor rules — find
the largest sections, and flag duplicated paragraphs that waste tokens
in every session.**

[English](README.md) · [中文](#快速开始)

指令文件总是悄悄变胖：一条规则从 AGENTS.md 被复制进三个 skill，某个
章节翻了一倍，于是每次会话还没开始提问，就先欠了几千 token。
context-budget 给你一份预算报告：每个文件的估算 token 与占比、按标题
划分的最大章节、跨文件的完全重复与近似重复段落，还有可以放进 CI 的
`--budget` 预算门禁。

- 零依赖，Python 3.9+，只用标准库，完全离线
- 默认扫描 `AGENTS.md`、`CLAUDE.md`、`.cursor/rules` 和
  `skills/*/SKILL.md`；也可以传任意文件/目录（目录递归扫
  `*.md`/`*.mdc`）
- 重复检测：规范化后的完全重复段落，加上 token 集合 Jaccard 相似度
  ≥ 0.9 的近似重复（中文用字二元组）。近似重复是 O(n²) 比较，上限
  400 段；完全重复对所有段落都查
- `--json` 输出与 `--strict` 退出码，方便接 CI

## 快速开始

```bash
pip install context-budget    # 发布到 PyPI 后
# 或从源码：
git clone https://github.com/Jacksonx01/context-budget.git
cd context-budget && pip install -e .
```

```bash
context-budget scan                     # 扫当前仓库的默认文件
context-budget scan examples --budget 8000
context-budget scan AGENTS.md skills/ --budget 8000 --strict   # CI 门禁
context-budget scan . --json
```

示例输出（`examples/` 里故意放了一段重复文字）：

```text
Context budget scan (token counts are heuristic estimates, not a real tokenizer)

 tokens~   share  file
     227   62.7%  examples/AGENTS.md
     135   37.3%  examples/skills/demo/SKILL.md
     362  100.0%  TOTAL (2 files)

Within budget: 362 / 8000 (4.5% used)

Duplicated paragraphs (~31 tokens wasted per session):
  [exact] ~31 tokens x2  examples/AGENTS.md:13, examples/skills/demo/SKILL.md:13
```

## token 是怎么估的（请先看这段）

数字是**启发式估算，不是真实分词器**：

| 文本 | 估算 |
|---|---|
| 中日韩文字（汉字/假名/谚文） | ≈ 每字 1 token |
| 拉丁字母等拼音文字 | ≈ 字符数 / 4 |
| 数字、标点、代码符号 | ≈ 字符数 / 2（更密） |
| 空白 | ≈ 字符数 / 8 |

不同模型的分词器不一样，混合指令文件的误差大约 ±20–30%。用来比较
文件大小、发现膨胀和重复、把总量控制在预算内，足够了；用来精确计费
不够。需要某模型的精确数字，请用那个模型自己的分词器。

## 选项

```text
context-budget scan [paths...] [--budget N] [--strict] [--json]
                    [--top N] [--min-dup-chars N]
```

- `--budget N`：估算总量超过 N token 时警告
- `--strict`：超预算时退出码为 1（不加则只警告）
- `--top N`：列出最大的 N 个章节（默认 10）
- `--min-dup-chars N`：参与重复检测的最小段落长度（默认 60，
  像「跑一下测试」这种短句不会被误报）

## 作为库使用

```python
from context_budget import scan_paths, estimate_tokens

report = scan_paths(["AGENTS.md", "skills"])
print(report.total_tokens, report.wasted_tokens)
for dup in report.duplicates:
    print(dup.kind, dup.locations)
```

## 边界

- 是估算，不是精确 token 数（见上）
- 重复检测以段落为单位；改写幅度很大的重复可能低于 0.9 相似度阈值
- 只报告、绝不改你的文件。砍什么由你决定

## 贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。最有价值的报告是扫描器判断
失误的真实指令文件（请先脱敏）。

## 许可证

MIT，见 [LICENSE](LICENSE)。
