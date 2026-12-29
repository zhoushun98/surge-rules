# surge-rules

给 Surge 用的两份规则集，每天自动更新。

| 名单 | 内容 |
| --- | --- |
| `Claude.list` | Claude / Anthropic 的域名和 IP，以及登录用的 hCaptcha |
| `AI.list` | 其他海外 AI：ChatGPT、Gemini、Grok、Copilot、Perplexity、Cursor 等，含 ChatGPT 语音的 IP |

`AI.list` 不含普通的谷歌、微软、GitHub 服务，也不含 Stripe、PayPal。

## 用法

Claude 要放在 AI 前面，最后的策略名换成自己的：

```ini
[Rule]
RULE-SET,https://raw.githubusercontent.com/zhoushun98/surge-rules/main/Claude.list,Claude,extended-matching,no-resolve
RULE-SET,https://raw.githubusercontent.com/zhoushun98/surge-rules/main/AI.list,AI,extended-matching,no-resolve
```

## 怎么改

两份 `.list` 是自动生成的，直接改会被覆盖。改 `custom/` 里的文件：

- `claude.txt`、`ai.txt`：上游没收的，每行一条 Surge 规则，不写策略
- `exclude.txt`：上游收了但不想要的域名

提交后 GitHub 会自动重新生成，一两分钟就好。Surge 默认每天更新一次规则集，急用时在 Surge 里手动更新外部资源。

本地试跑：`uv run build.py`

`build.py` 里有一份防误伤名单（谷歌、GitHub、Stripe、PayPal 等）。只要有规则会命中它们，就报错并保留旧名单。

## 来源

- 域名：[v2fly/domain-list-community](https://github.com/v2fly/domain-list-community)（MIT）
- ChatGPT 语音 IP：[OpenAI 官方清单](https://openai.com/chatgpt-voice.json)
