#!/usr/bin/env python3
"""巨潮资讯网（cninfo）公告抓取 — 入口脚本

流程:
1. 连接数据库（配置来自 .env）。
2. 初始化数据表（不存在则创建）。
3. 查询 source_type='cninfo' 的 crawl targets（target_identifier 为搜索关键词）。
4. 对每个启用的 target 执行一次抓取周期:
   a. notify_crawl_start
   b. 调用全文检索接口分页抓取公告并下载 PDF
   c. 写入数据库
   d. notify_crawl_end
"""

import argparse
import sys
import time

import psycopg2
from financial_hub_postgres import FinancialHubClient

import config
import db
from scraper import CninfoScraper


def get_db_connection():
    """创建并返回 PostgreSQL 数据库连接。"""
    return psycopg2.connect(
        host=config.POSTGRES_HOST,
        port=config.POSTGRES_PORT,
        user=config.POSTGRES_USER,
        password=config.POSTGRES_PASSWORD,
        dbname=config.POSTGRES_DB,
    )


def main():
    parser = argparse.ArgumentParser(description="巨潮资讯网公告抓取器")
    parser.add_argument(
        "--target-id", type=int, default=None,
        help="指定 crawl_target ID（不指定则从数据库查询 cninfo 类型的目标）",
    )
    parser.add_argument(
        "-k", "--keyword", type=str, default=None,
        help="直接指定搜索关键词（不依赖数据库 target，适合临时抓取）",
    )
    parser.add_argument(
        "-n", "--max-items", type=int, default=0,
        help="每个目标最多抓取条数（默认 0 表示不限制）",
    )
    parser.add_argument(
        "-f", "--file-path", type=str, default=None,
        help="指定文件下载位置（默认使用 config.OUTPUT_DIR）",
    )
    parser.add_argument(
        "--no-pdf", action="store_true",
        help="不下载 PDF 原文，仅抓取元数据",
    )
    args = parser.parse_args()

    print("=" * 60)
    print(" 巨潮资讯网 (cninfo) 公告抓取器")
    print("=" * 60)

    download_pdf = False if args.no_pdf else None

    conn = get_db_connection()

    try:
        # 检测并创建数据表
        db.ensure_tables(conn)

        # 模式一: 直接用关键词抓取（不依赖数据库 target）
        if args.keyword:
            print(f"\n[*] 直接抓取模式，关键词: {args.keyword}")
            scraper = CninfoScraper(
                keyword=args.keyword,
                max_items=args.max_items,
                output_dir=args.file_path,
                download_pdf=download_pdf,
            )
            records, items_new = scraper.run(conn=conn)
            print(f"\n[完成] 共获取 {len(records)} 条，新增 {items_new} 条")
            return

        # 模式二: 从数据库 crawl targets 驱动
        client = FinancialHubClient(conn)

        if args.target_id:
            target = client.get_crawl_target_by_id(args.target_id)
            if not target:
                print(f"[ERROR] 未找到 target_id={args.target_id}", file=sys.stderr)
                sys.exit(1)
            targets = [target]
        else:
            targets = client.get_crawl_targets(source_type="cninfo", enabled=True)

        if not targets:
            print("[ERROR] 数据库中没有找到可用的 cninfo 抓取目标，终止运行", file=sys.stderr)
            sys.exit(1)

        for target in targets:
            keyword = target.target_identifier or ""
            print(f"\n[*] 处理目标: {target.target_name} (id={target.id}, 关键词={keyword})")

            run = client.notify_crawl_start(
                target_id=target.id,
                component_name=config.COMPONENT_NAME,
                metadata={"trigger": "manual", "max_items": args.max_items},
            )

            start_time = time.time()
            try:
                scraper = CninfoScraper(
                    keyword=keyword,
                    max_items=args.max_items,
                    output_dir=args.file_path,
                    download_pdf=download_pdf,
                )
                records, items_new = scraper.run(conn=conn)
                duration_ms = int((time.time() - start_time) * 1000)

                client.notify_crawl_end(
                    run_id=run.id,
                    target_id=target.id,
                    component_name=config.COMPONENT_NAME,
                    success=True,
                    items_found=len(records),
                    items_new=items_new,
                    duration_ms=duration_ms,
                )
                print(f"\n[完成] 共获取 {len(records)} 条，新增 {items_new} 条")

            except Exception as e:
                duration_ms = int((time.time() - start_time) * 1000)
                client.notify_crawl_end(
                    run_id=run.id,
                    target_id=target.id,
                    component_name=config.COMPONENT_NAME,
                    success=False,
                    error_message=str(e),
                    duration_ms=duration_ms,
                )
                print(f"\n[ERROR] 抓取失败: {e}", file=sys.stderr)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
