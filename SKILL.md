---
name: cninfo-query
description: Query cninfo (巨潮资讯网) listed-company announcements stored in the local PostgreSQL database using natural language. Search announcements by stock code, stock name, keyword, title, or date range; list stocks; and view statistics. Read-only — no data modification.
metadata:
  openclaw:
    emoji: "📈"
    requires:
      bins:
        - python3
---

# 巨潮资讯网公告数据库查询 Skill

This skill answers natural-language questions about cninfo (巨潮资讯网) listed-company
announcements that have been previously crawled and stored in a PostgreSQL database
(`cninfo_announcements` table).

**This skill is strictly read-only. It never inserts, updates, or deletes any data.**

## When to use

Use this skill when the user wants to:
- Read or search cninfo announcements from the database
- List stocks / companies that have been crawled
- Find announcements by stock code, stock name, keyword, title, or date range
- View a specific announcement record
- Get statistics on crawled cninfo announcements

Do **NOT** use this skill when the user wants to crawl/download new announcements from
cninfo (that is the crawler workflow in `main.py`).

If the database is not yet set up (no `.venv/` or `.env`, or connection errors),
run the **`cninfo-setup`** skill (`SKILL_SETUP.md`) first.

## How to use

Translate the user's natural-language request into one of the commands below.
All commands share the same base invocation:

```bash
{baseDir}/.venv/bin/python {baseDir}/query_db.py <command> [options]
```

### 1. List stocks

```bash
{baseDir}/.venv/bin/python {baseDir}/query_db.py stocks
```

Returns every stock/company that has announcements, with counts and date ranges.

### 2. Query announcements

```bash
{baseDir}/.venv/bin/python {baseDir}/query_db.py announcements [options]
```

Options:
- `--code CODE` — Filter by exact stock code (e.g. `600519`)
- `--name NAME` — Filter by stock name (fuzzy, case-insensitive)
- `--keyword KW` — Filter by the keyword used during crawl
- `--type TYPE` — Filter by document category (e.g. `年度报告` / `一季度报告` / `利润分配` / `股份回购` / `其他公告`)
- `--search KEYWORD` — Search in the announcement title (case-insensitive)
- `--since YYYY-MM-DD` — Start date (inclusive)
- `--until YYYY-MM-DD` — End date (inclusive)
- `--limit N` — Max results (default: 20, max: 500)
- `--offset N` — Skip first N results (for pagination)
- `--id ID` — Fetch a single announcement by its database ID

### 3. View statistics

```bash
{baseDir}/.venv/bin/python {baseDir}/query_db.py stats [--code CODE]
```

Returns total announcements, distinct stock count, and per-stock counts with date ranges.

## Output format

Each announcement is output in a stable structured format:

```
ID: <id>
标题: <title>
来源: cninfo
股票代码: <sec_code>
股票简称: <sec_name>
文档类别: <doc_type>
公告时间: <announced_at>
关键词: <keyword>
PDF链接: <pdf_url>
状态: <status>
本地文件: <local_path>   (if present)
```

Announcements are separated by `============` lines.

**文档类别 (`doc_type`)** 由公告标题推断（全文检索接口不返回可读类别），可能的取值包括：
`年度报告` / `半年度报告` / `一季度报告` / `三季度报告` / `业绩预告` / `业绩快报` /
`招股说明书` / `上市公告书` / `股东大会` / `利润分配` / `股份回购` / `增发配股` /
`可转债` / `股权激励` / `监管问询` / `人事变动` / `风险提示` / `招募说明书` / `其他公告`。
原始分类编码保存在数据库 `type_code` 字段（`announcementType`，供高级用途参考）。

## Examples

User says: "看看数据库里有哪些股票的公告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py stocks`

User says: "搜索标题里包含‘股东会’的公告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py announcements --search 股东会`

User says: "查一下贵州茅台 600519 最近10条公告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py announcements --code 600519 --limit 10`

User says: "查贵州茅台的公告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py announcements --name 茅台`

User says: "只看茅台的年度报告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py announcements --code 600519 --type 年度报告`

User says: "查所有利润分配类的公告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py announcements --type 利润分配`

User says: "查看ID为42的公告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py announcements --id 42`

User says: "2026年1月到3月的所有公告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py announcements --since 2026-01-01 --until 2026-03-31`

User says: "cninfo数据库里有多少公告"
→ Run: `{baseDir}/.venv/bin/python {baseDir}/query_db.py stats`

## Setup

This skill shares the virtual environment and `.env` with the cninfo crawler.
If the environment is missing, run the `cninfo-setup` skill (`SKILL_SETUP.md`).
Database connection is configured via `{baseDir}/.env` (read-only user).
