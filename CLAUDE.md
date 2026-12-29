# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

给 Surge 用的两份规则集：`Claude.list`（Claude / Anthropic）和 `AI.list`（其他海外 AI）。Surge 直接订阅 GitHub `main` 分支上的 raw 文件，所以推到 `main` 就等于发布。

## 命令

```bash
uv run build.py   # 重新合成两份名单，几秒钟，需要联网
git diff --stat   # 看名单实际变了什么
```

没有测试和 lint，`build.py` 自带的校验就是唯一的检查，改完 `custom/` 或 `build.py` 都要跑一遍。

## 不要直接改 `.list`

两份 `.list` 是 `build.py` 的产物，手改会被覆盖。要改内容，改 `custom/`：

- `claude.txt`、`ai.txt`：补上游没收的。每行一条 Surge 规则，不写策略；`no-resolve` 也不用写，IP 类规则会自动加上，类型和值之后的内容都会被丢掉。
- `exclude.txt`：去掉上游收了但不想要的。每行一个裸域名，子域名一起去掉。只作用于 AI 的上游名单，不影响 `claude.txt`、`ai.txt` 和 Claude 的上游名单。

## 合成流程（`build.py`）

1. 从 v2fly/domain-list-community 取 `anthropic` 和 `category-ai-!cn`，递归展开 `include`。上游的 `regexp` 条目 Surge 不支持，直接跳过；需要的话在 `custom/ai.txt` 里用 `DOMAIN-WILDCARD` 补。
2. AI 部分先按 `exclude.txt` 过滤，再并入 `ai.txt` 和 OpenAI 官方的 ChatGPT 语音 IP。
3. 去重：被更宽的规则包含的 `DOMAIN` / `DOMAIN-SUFFIX` 会删掉。`AI.list` 还会去掉 `Claude.list` 已覆盖的条目，所以 Surge 里 `Claude.list` 必须排在 `AI.list` 前面。
4. 写入前用 `GUARD` 名单（谷歌、微软、GitHub、Stripe、PayPal 等普通网站）逐条检查，任何规则命中就退出。

自己加的规则没出现在 `.list` 里，多半是第 3 步去重去掉了，不是出错。

## 约定

- **宁可不更新，也不发布错的**：来源取不到、条目数异常少、写法不认识、命中 `GUARD`，都用 `sys.exit` 报错退出，不要改成跳过或兜底。命中 `GUARD` 时应该收窄规则，而不是从 `GUARD` 里删域名。
- 两份名单都检查通过后才一起写入，新加的校验要放在写入之前。
- **只用 Python 标准库**：CI 直接跑 `python3 build.py`，没有安装依赖的步骤。
- `AI.list` 不收普通的谷歌、微软、GitHub 服务，也不收 Stripe、PayPal。云厂商的域名只收 AI 接口那部分，用具体子域名或 `DOMAIN-WILDCARD` 写。
- 注释、报错、commit message 都用中文。

## 自动更新

`.github/workflows/update.yml` 每天北京时间 4:17 运行，`custom/`、`build.py` 或工作流本身推到 `main` 时也会运行；名单有变化就由 github-actions[bot] 直接提交到 `main`。因此本地推送前先拉取一次，远端常会多出机器人的提交。
