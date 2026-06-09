"""巨潮资讯网（cninfo）爬虫数据库操作模块"""

import json
import os


SCHEMA_FILE = os.path.join(os.path.dirname(__file__), "schema.sql")


def ensure_tables(conn):
    """检测并创建数据表（基于 schema.sql）。"""
    with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    with conn.cursor() as cur:
        cur.execute(schema_sql)
    conn.commit()
    print("[DB] 数据表检查/创建完成")


def get_existing_ids(conn) -> set[str]:
    """查询已存在的 announcement_id 集合，用于去重。"""
    with conn.cursor() as cur:
        cur.execute("SELECT announcement_id FROM cninfo_announcements")
        return {row[0] for row in cur.fetchall()}


def insert_announcement(conn, record: dict, keyword: str = "") -> bool:
    """插入一条公告记录。如果 announcement_id 已存在则更新，返回是否成功。"""
    ann_id = record.get("announcement_id", "")
    if not ann_id:
        return False

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO cninfo_announcements
                (announcement_id, sec_code, sec_name, title, doc_type, type_code,
                 keyword, announced_at, adjunct_url, pdf_url, local_path, status, raw_data)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (announcement_id) DO UPDATE SET
                doc_type = EXCLUDED.doc_type,
                type_code = EXCLUDED.type_code,
                local_path = EXCLUDED.local_path,
                status = EXCLUDED.status,
                updated_at = NOW()
            RETURNING id
            """,
            (
                ann_id,
                record.get("sec_code", ""),
                record.get("sec_name", ""),
                record.get("title", ""),
                record.get("doc_type", "其他公告"),
                record.get("type_code", ""),
                keyword,
                record.get("announced_at"),
                record.get("adjunct_url", ""),
                record.get("pdf_url", ""),
                record.get("local_path", ""),
                record.get("status", "ready"),
                json.dumps(record.get("raw_data", {}), ensure_ascii=False, default=str),
            ),
        )
    conn.commit()
    return True


def update_announcement_status(conn, announcement_id: str, status: str, local_path: str | None = None):
    """更新公告的状态和本地路径。"""
    if local_path is not None:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE cninfo_announcements
                SET status = %s, local_path = %s, updated_at = NOW()
                WHERE announcement_id = %s
                """,
                (status, local_path, announcement_id),
            )
    else:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE cninfo_announcements
                SET status = %s, updated_at = NOW()
                WHERE announcement_id = %s
                """,
                (status, announcement_id),
            )
    conn.commit()
