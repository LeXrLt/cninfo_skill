---
name: cninfo-crawl
description: Launch the cninfo (巨潮资讯网) announcement crawler for a company or topic the user names. Use the user's keyword (company name, stock code, or topic) directly as the full-text search term, then run the crawler to download announcement PDFs into the user's current project directory. Use whenever the user wants to fetch/scrape/download cninfo disclosures/announcements.
metadata:
  openclaw:
    emoji: "📑"
    requires:
      bins: ["python3"]
---

# 巨潮资讯网（cninfo）公告爬虫启动 Skill

本 skill 指引 agent 根据用户给出的**公司名、股票代码或主题关键词**，主动启动巨潮资讯网公告爬虫，抓取相关公告并下载 PDF 原文。

## ⛔ 绝对禁止事项（最高优先级）

1. **严禁修改本 skill 中的任何源文件。** 包括但不限于 `main.py`、`scraper.py`、`config.py`、`db.py`、`schema.sql`、`requirements.txt`、`.env.example` 及任何 `.py` 文件。用户不具备改代码和 debug 的能力，任何代码改动都可能造成不可恢复的破坏。
2. 如果爬虫报错，**不要**通过改源码"修复"。只能：检查环境配置（见 `SKILL_SETUP.md`）、检查数据库连接、确认关键词是否正确，或如实把错误反馈给用户。
3. 允许的操作仅限于：通过命令行参数运行 `main.py`（它会自动建表，关键词模式下也无需手动写库）。
4. 启动爬虫前，请始终向用户回显你将要检索的**关键词**，避免抓错对象。

## When to use

当用户表达类似以下意图时使用本 skill：
- "帮我抓取贵州茅台的公告"
- "下载 000001 平安银行最近的公告"
- "爬一下巨潮上关于‘回购’的公告"
- "把某公司在巨潮的披露文件拉下来"

用户给出的关键词可能是：**公司全名/简称**（如 `贵州茅台`）、**股票代码**（如 `600519`、`000001`）或 **主题词**（如 `回购`、`年度报告`）。巨潮全文检索接口直接支持这些作为 `searchkey`，**无需**像 SEC 那样做 CIK 解析，也**无需**手动登记数据库目标。

## 工作原理

`main.py` 提供 `-k/--keyword` 直接抓取模式：直接以关键词调用巨潮全文检索接口分页抓取公告、下载 PDF 并写库，**无需事先在 `crawl_targets` 中登记目标**。因此核心是：**关键词 → `main.py -k <关键词>`。**

入库去重基于 `announcement_id`：已抓取过的公告会自动跳过，不重复下载。

## Step 0: 确认环境就绪

确认 `{baseDir}/.venv` 与 `{baseDir}/.env` 已存在。若未配置，先执行 `SKILL_SETUP.md`。**不要**在此步骤修改任何文件。

## Step 1: 确定检索关键词

- 直接采用用户给出的公司名 / 股票代码 / 主题词作为关键词，无需外部解析。
- 向用户回显将要检索的关键词以确认（例如："将在巨潮检索关键词『贵州茅台』"）。
- 若用户表述含糊（如只说"那家公司"），用 `ask_user_question` 让其明确公司名或股票代码。**不要**自行猜测关键词。

## Step 2: 启动爬虫

用确定好的关键词运行爬虫。**仅通过命令行参数运行，禁止改动 `main.py`。**

**默认行为：抓取最新的 100 条公告**（`-n 100`）。已入库的公告会按 `announcement_id` 自动去重跳过，不会重复下载。

**下载目录（重要）：** 本 skill 通常在 Codex 中由用户主动调用。当用户主动触发抓取时，**必须用 `-f` 把下载目录指定为 Codex 当前项目目录**（即用户当前所在的工作目录，下文记为 `{projectDir}`），把结果落在用户项目里，而**不要**写入 skill 自身的 `{baseDir}/output/`。建议放到项目下的子目录以保持整洁：

```bash
{baseDir}/.venv/bin/python {baseDir}/main.py -k "<关键词>" -n 100 -f {projectDir}/cninfo_announcements
```

> `{projectDir}` 取 Codex 当前项目根目录（如不确定，可用当前工作目录 `pwd`）。PDF 原文保存到 `{projectDir}/cninfo_announcements/pdf/`，JSON 汇总在 `{projectDir}/cninfo_announcements/`。仅在非 Codex 场景或用户明确要求时才省略 `-f`，此时回退到默认的 `{baseDir}/output/`。

按需调整数量与范围：

| 用户意图 | 命令 |
|---|---|
| 默认（最新 100 条） | `... main.py -k "<关键词>" -n 100 -f {projectDir}/cninfo_announcements` |
| 指定数量（如最新 30 条） | `... main.py -k "<关键词>" -n 30 -f {projectDir}/cninfo_announcements` |
| **用户明确要求全量** | `... main.py -k "<关键词>" -n 0 -f {projectDir}/cninfo_announcements` |
| 只要元数据、不下载 PDF | 追加 `--no-pdf` |

**仅当用户明确要求「全部 / 全量 / 所有公告」时才用 `-n 0`（不限制）**，否则一律使用默认的 100 条限量，避免一次性抓取过多触发频率限制。

## Step 3: 汇报结果

爬虫运行结束后向用户汇报：
- 检索的关键词。
- 本次「共获取 / 新增」的条数（见程序输出 `[完成]` 行）。
- 结果位置：默认在 `-f` 指定目录下（Codex 场景即 `{projectDir}/cninfo_announcements/`）——JSON 汇总在该目录根，PDF 原文在其 `pdf/` 子目录；数据同时写入数据库 `cninfo_announcements` 表。

## 完整示例

用户："帮我爬贵州茅台的公告"
1. Step 1：关键词 = `贵州茅台`，回显确认。
2. Step 2：`main.py -k "贵州茅台" -n 100 -f {projectDir}/cninfo_announcements`。
3. Step 3：汇报数量与输出路径。

用户："下载 000001 的所有公告"
1. Step 1：关键词 = `000001`（股票代码），回显确认。
2. Step 2：因用户要求全部，用 `-n 0`：`main.py -k "000001" -n 0 -f {projectDir}/cninfo_announcements`。
3. Step 3：汇报。

用户："只要‘回购’相关公告的清单，不用下 PDF"
1. Step 1：关键词 = `回购`。
2. Step 2：`main.py -k "回购" -n 100 --no-pdf -f {projectDir}/cninfo_announcements`。
3. Step 3：汇报。

## 故障排查（不改源码）

| 现象 | 处理方式 |
|---|---|
| 数据库连不上 | 检查 `.env`（见 `SKILL_SETUP.md`），确认 PostgreSQL 可达、读写用户凭据正确 |
| `未检索到任何公告` | 关键词可能不准，建议换用公司全称或股票代码，与用户确认后重试 |
| 请求失败 / 超时 | 巨潮接口有频率限制；程序已自带重试，稍后再试或检查网络 |
| PDF 下载失败 | 个别公告附件缺失或临时不可用，可重跑续传；或加 `--no-pdf` 仅取元数据 |
| 缺少依赖报错 | 按 `SKILL_SETUP.md` 重新安装依赖，**不要**改源码 |

## 项目结构参考（只读，禁止修改其中源文件）

```
{baseDir}/
├── main.py             ← 爬虫入口（仅可用命令行参数运行，禁止修改）
├── scraper.py          ← 全文检索抓取逻辑（禁止修改）
├── config.py           ← 配置（禁止修改）
├── db.py               ← 数据库写入（禁止修改）
├── schema.sql          ← 表结构（禁止修改）
├── .env                ← 环境配置（凭据，不入库）
├── output/             ← 默认输出目录（未指定 -f 时使用）
├── SKILL.md            ← 本文件（爬虫启动 skill）
└── SKILL_SETUP.md      ← 环境初始化 skill
```
