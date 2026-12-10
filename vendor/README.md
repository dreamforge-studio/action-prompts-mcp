# vendor/ — 生成器内联副本（只复制，不改逻辑）

本目录是 `action-prompt-generator` 技能核心文件的**逐字副本**，使本仓库自包含：
仓库根目录就是构建上下文，不依赖本机 `~/workspace/custom-skills/`。

| 文件 | 来源 | 版本 | md5（复制时） |
|---|---|---|---|
| `action_prompt_gen.py` | `custom-skills/action-prompt-generator/scripts/action_prompt_gen.py` | v1.1.1（已修 `sent_subject` 崩溃 bug） | `d8cb4508a1a5d815c21470dddf3d25a9` |
| `verb_lexicon.json` | `custom-skills/action-prompt-generator/scripts/verb_lexicon.json` | v1.0.0 | `ca0c3dc07d2d933aa5980bf6e523b24b` |
| `samples/input-coldopen.txt` | `custom-skills/action-prompt-generator/samples/input-coldopen.txt` | — | `3ee404ee48be48198482631ec02f993a` |

规则：
- **不要直接改这里的文件**。生成器逻辑的唯一来源是技能仓库
  `~/workspace/custom-skills/action-prompt-generator/`；有 bug 或改动先修技能，
  再重新复制到这里，并更新上表 md5 与版本。
- 复制后必须重跑 `tests/test_client.py`（19 项比对以技能 CLI 为基准），
  确认 MCP 输出与技能 CLI 逐字一致才算同步完成。
- 词库加载路径：`action_prompt_gen.py` 用自身所在目录找 `verb_lexicon.json`
  （`LEX_PATH = os.path.join(HERE, "verb_lexicon.json")`），两文件必须同目录。
