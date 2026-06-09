"""
巨潮资讯网（cninfo）公告数据库只读查询工具。

提供对 cninfo_announcements 表的 CLI 查询访问。
严格只读 — 不执行 INSERT / UPDATE / DELETE。

Usage:
    python query_db.py stocks
    python query_db.py announcements [--code CODE] [--name NAME] [--keyword KW]
                                     [--search KEYWORD] [--since DATE] [--until DATE]
                                     [--limit N] [--offset N] [--id ID]
    python query_db.py stats [--code CODE]
"""

import os
import json
import argparse

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv


# 从 .env 加载环境变量（与爬虫共用）
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


def get_db_connection():
    """使用 .env 配置（只读用户）创建只读数据库连接。"""
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        user=os.getenv("POSTGRES_READONLY_USER", "hub_readonly"),
        password=os.getenv("POSTGRES_READONLY_PASSWORD", "hub_password"),
        dbname=os.getenv("POSTGRES_DB", "financial_hub"),
    )
    conn.set_session(readonly=True, autocommit=True)
    return conn


# ---------------------------------------------------------------------------
# 输出格式 — 为 AI Agent 消费提供稳定结构
# ---------------------------------------------------------------------------

ITEM_SEPARATOR = "\n" + "=" * 60 + "\n"


def format_stock(row: dict) -> str:
    """格式化单条股票/公司聚合记录。"""
    lines = [
        f"股票代码: {row.get('sec_code') or '(未知)'}",
        f"股票简称: {row.get('sec_name') or ''}",
        f"公告数量: {row.get('cnt', 0)}",
        f"最早公告: {row.get('earliest') or 'N/A'}",
        f"最新公告: {row.get('latest') or 'N/A'}",
    ]
    return "\n".join(lines)


def format_announcement(row: dict) -> str:
    """以稳定输出结构格式化单条公告记录。"""
    lines = [
        f"ID: {row.get('id')}",
        f"标题: {row.get('title') or '(无标题)'}",
        f"来源: cninfo",
        f"股票代码: {row.get('sec_code') or ''}",
        f"股票简称: {row.get('sec_name') or ''}",
        f"文档类别: {row.get('doc_type') or ''}",
        f"公告时间: {row.get('announced_at') or ''}",
        f"关键词: {row.get('keyword') or ''}",
        f"PDF链接: {row.get('pdf_url') or ''}",
        f"状态: {row.get('status') or ''}",
    ]

    local_path = row.get("local_path") or ""
    if local_path:
        lines.append(f"本地文件: {local_path}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 查询函数
# ---------------------------------------------------------------------------

def cmd_stocks(conn, args):
    """列出所有有公告记录的股票/公司。"""
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            """
            SELECT sec_code, sec_name,
                   COUNT(*) AS cnt,
                   MIN(announced_at) AS earliest,
                   MAX(announced_at) AS latest
            FROM cninfo_announcements
            GROUP BY sec_code, sec_name
            ORDER BY cnt DESC
            """
        )
        rows = cur.fetchall()

    if not rows:
        print("没有找到任何股票记录。")
        return

    print(f"共 {len(rows)} 只股票/公司:\n")
    print(ITEM_SEPARATOR.join(format_stock(r) for r in rows))


def cmd_announcements(conn, args):
    """按可选过滤条件查询公告记录。"""
    conditions = []
    params = []

    if args.code:
        conditions.append("sec_code = %s")
        params.append(args.code)

    if args.name:
        conditions.append("sec_name ILIKE %s")
        params.append(f"%{args.name}%")

    if args.keyword:
        conditions.append("keyword ILIKE %s")
        params.append(f"%{args.keyword}%")

    if args.type:
        conditions.append("doc_type = %s")
        params.append(args.type)

    if args.search:
        conditions.append("title ILIKE %s")
        params.append(f"%{args.search}%")

    if args.since:
        conditions.append("announced_at >= %s")
        params.append(args.since)

    if args.until:
        conditions.append("announced_at <= %s")
        params.append(args.until)

    if args.id:
        conditions.append("id = %s")
        params.append(args.id)

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    limit = min(args.limit, 500)
    offset = args.offset

    sql = f"""
        SELECT *
        FROM cninfo_announcements
        {where}
        ORDER BY announced_at DESC NULLS LAST
        LIMIT %s OFFSET %s
    """
    query_params = params + [limit, offset]

    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, query_params)
        rows = cur.fetchall()

    if not rows:
        print("没有找到匹配的公告记录。")
        return

    count_sql = f"SELECT COUNT(*) FROM cninfo_announcements {where}"
    with conn.cursor() as cur:
        cur.execute(count_sql, params)
        total = cur.fetchone()[0]

    print(f"查询结果: {len(rows)} 条 (共 {total} 条匹配, "
          f"offset={offset}, limit={limit})\n")
    print(ITEM_SEPARATOR.join(format_announcement(r) for r in rows))


def cmd_stats(conn, args):
    """显示统计概览。"""
    code_filter = ""
    params = []
    if args.code:
        code_filter = "WHERE sec_code = %s"
        params = [args.code]

    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        # 股票/公司数量
        cur.execute(
            f"SELECT COUNT(DISTINCT sec_code) AS cnt FROM cninfo_announcements {code_filter}",
            params,
        )
        stock_count = cur.fetchone()["cnt"]

        # 按股票统计
        cur.execute(
            f"""
            SELECT sec_code, sec_name, COUNT(*) AS cnt,
                   MIN(announced_at) AS earliest,
                   MAX(announced_at) AS latest
            FROM cninfo_announcements
            {code_filter}
            GROUP BY sec_code, sec_name
            ORDER BY cnt DESC
            LIMIT 20
            """,
            params,
        )
        stock_rows = cur.fetchall()

        # 按文档类别统计
        cur.execute(
            f"""
            SELECT doc_type, COUNT(*) AS cnt
            FROM cninfo_announcements
            {code_filter}
            GROUP BY doc_type
            ORDER BY cnt DESC
            """,
            params,
        )
        type_rows = cur.fetchall()

        # 公告总数
        cur.execute(
            f"SELECT COUNT(*) AS cnt FROM cninfo_announcements {code_filter}",
            params,
        )
        total = cur.fetchone()["cnt"]

    header = "巨潮资讯 (cninfo) 统计概览"
    if args.code:
        header += f" (股票代码: {args.code})"

    lines = [
        header,
        f"股票/公司总数: {stock_count}",
        f"公告总数: {total}",
        "",
        "按股票统计 (Top 20):",
    ]
    for r in stock_rows:
        lines.append(
            f"  {r['sec_code'] or '(未知)'} {r['sec_name'] or ''}: {r['cnt']} 条 "
            f"(最早: {r['earliest'] or 'N/A'}, 最新: {r['latest'] or 'N/A'})"
        )

    lines.append("")
    lines.append("按文档类别统计:")
    for r in type_rows:
        lines.append(f"  {r['doc_type'] or '(未知)'}: {r['cnt']} 条")

    print("\n".join(lines))


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="巨潮资讯网公告数据库只读查询工具",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # --- stocks ---
    subparsers.add_parser("stocks", help="列出所有有公告记录的股票/公司")

    # --- announcements ---
    p_ann = subparsers.add_parser("announcements", help="查询公告记录")
    p_ann.add_argument("--code", type=str, default=None, help="按股票代码过滤 (如 600519)")
    p_ann.add_argument("--name", type=str, default=None, help="按股票简称模糊过滤")
    p_ann.add_argument("--keyword", type=str, default=None, help="按抓取关键词过滤")
    p_ann.add_argument("--type", type=str, default=None,
                       help="按文档类别精确过滤 (如 年度报告 / 一季度报告 / 利润分配 / 其他公告)")
    p_ann.add_argument("--search", type=str, default=None, help="按关键词搜索公告标题")
    p_ann.add_argument("--since", type=str, default=None,
                       help="起始日期 (含), 格式 YYYY-MM-DD")
    p_ann.add_argument("--until", type=str, default=None,
                       help="截止日期 (含), 格式 YYYY-MM-DD")
    p_ann.add_argument("--limit", type=int, default=20, help="返回条数上限 (默认 20, 最大 500)")
    p_ann.add_argument("--offset", type=int, default=0, help="跳过前 N 条 (分页用)")
    p_ann.add_argument("--id", type=int, default=None, help="按数据库 ID 精确查询单条")

    # --- stats ---
    p_stats = subparsers.add_parser("stats", help="查看统计信息")
    p_stats.add_argument("--code", type=str, default=None, help="按股票代码过滤统计")

    args = parser.parse_args()

    conn = get_db_connection()
    try:
        if args.command == "stocks":
            cmd_stocks(conn, args)
        elif args.command == "announcements":
            cmd_announcements(conn, args)
        elif args.command == "stats":
            cmd_stats(conn, args)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
