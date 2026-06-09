"""巨潮资讯网（cninfo）全文检索公告抓取器"""

import json
import os
import time
from datetime import datetime, timezone
from typing import Any

import requests
from urllib.parse import quote

import config
import db


# 文档类别推断规则：按顺序匹配标题关键词，命中即归类。
# 全文检索接口不返回可读类别（announcementTypeName 恒为 null），故从标题推断。
DOC_TYPE_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("年度报告", ("年度报告", "年报")),
    ("半年度报告", ("半年度报告", "半年报")),
    ("一季度报告", ("第一季度报告", "一季度报告", "一季报")),
    ("三季度报告", ("第三季度报告", "三季度报告", "三季报")),
    ("业绩预告", ("业绩预告",)),
    ("业绩快报", ("业绩快报",)),
    ("招股说明书", ("招股说明书", "招股意向书")),
    ("上市公告书", ("上市公告书",)),
    ("股东大会", ("股东大会", "股东会")),
    ("利润分配", ("利润分配", "分红", "派息", "现金分红")),
    ("股份回购", ("回购",)),
    ("增发配股", ("非公开发行", "向特定对象发行", "配股", "增发", "募集资金")),
    ("可转债", ("可转换公司债券", "可转债")),
    ("股权激励", ("股权激励", "限制性股票", "股票期权")),
    ("监管问询", ("问询函", "关注函", "监管函", "处罚")),
    ("人事变动", ("辞职", "聘任", "选举", "独立董事候选人", "董事会决议", "监事会决议")),
    ("风险提示", ("风险提示", "异常波动", "退市")),
    ("招募说明书", ("招募说明书", "基金合同")),
]


def classify_doc_type(title: str) -> str:
    """根据公告标题推断文档类别，未命中则归为「其他公告」。"""
    if not title:
        return "其他公告"
    for label, keywords in DOC_TYPE_RULES:
        for kw in keywords:
            if kw in title:
                return label
    return "其他公告"


class CninfoScraper:
    """巨潮资讯网公告爬取器，基于全文检索接口分页抓取并下载 PDF 原文。"""

    def __init__(
        self,
        keyword: str,
        page_size: int = config.PAGE_SIZE,
        max_items: int = 0,
        output_dir: str | None = None,
        download_pdf: bool | None = None,
    ):
        self.session = requests.Session()
        self.session.headers.update(config.HEADERS)
        self.keyword = keyword
        self.page_size = page_size
        self.max_items = max_items          # 0 表示不限制
        self.search_url = config.SEARCH_URL
        self.static_base = config.STATIC_BASE_URL
        self.timeout = config.REQUEST_TIMEOUT
        self.max_retries = config.MAX_RETRIES
        self.retry_delay = config.RETRY_DELAY
        self.page_delay = config.PAGE_DELAY
        self.download_batch = config.DOWNLOAD_BATCH
        self.download_delay = config.DOWNLOAD_DELAY
        self.download_pdf = config.DOWNLOAD_PDF if download_pdf is None else download_pdf
        self.output_dir = output_dir if output_dir else config.OUTPUT_DIR

        os.makedirs(self.output_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # 网络请求
    # ------------------------------------------------------------------

    def search(self, page_no: int = 1) -> dict[str, Any]:
        """调用全文检索接口，返回单页 JSON 结果（带重试）。"""
        payload = {
            "searchkey": self.keyword,
            "pageNum": page_no,
            "pageSize": self.page_size,
        }
        headers = dict(config.HEADERS)
        headers["Referer"] = (
            "https://www.cninfo.com.cn/new/fulltextSearch"
            f"?notautosubmit=&keyWord={quote(self.keyword)}"
        )

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.session.post(
                    self.search_url, headers=headers, data=payload, timeout=self.timeout
                )
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                if attempt < self.max_retries:
                    wait = self.retry_delay * attempt
                    print(f"[!] 请求失败 (第{attempt}次): {e}")
                    print(f"    等待 {wait} 秒后重试...")
                    time.sleep(wait)
                else:
                    raise

    def fetch_all(self) -> list[dict[str, Any]]:
        """分页抓取所有匹配公告，直到 hasMore=False 或达到 max_items。"""
        print(f"[*] 开始检索关键词: {self.keyword}")
        results: list[dict[str, Any]] = []
        page_no = 1

        while True:
            data = self.search(page_no)
            if "error" in data:
                raise RuntimeError(data["error"])

            announcements = data.get("announcements") or []
            if not announcements:
                break

            results.extend(announcements)
            total = data.get("totalRecordNum", "?")
            print(f"[+] 第 {page_no} 页: +{len(announcements)} 条 "
                  f"(累计 {len(results)} / 共 {total})")

            # 达到上限则截断退出
            if self.max_items and len(results) >= self.max_items:
                results = results[: self.max_items]
                break

            if not data.get("hasMore"):
                break

            page_no += 1
            time.sleep(self.page_delay)

        print(f"[+] 检索完成，共 {len(results)} 条")
        return results

    # ------------------------------------------------------------------
    # 字段解析与下载
    # ------------------------------------------------------------------

    @staticmethod
    def _ms_to_datetime(ms: Any) -> datetime | None:
        """毫秒时间戳转 datetime（带 UTC 时区）。"""
        if ms is None or ms == "":
            return None
        try:
            return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)
        except (ValueError, TypeError, OSError):
            return None

    def parse_announcement(self, item: dict[str, Any]) -> dict[str, Any]:
        """将原始公告条目规范化为统一的记录结构。"""
        adjunct_url = item.get("adjunctUrl", "") or ""
        pdf_url = self.static_base + adjunct_url if adjunct_url else ""

        # 唯一标识优先取 announcementId，缺失时回退到 adjunctUrl
        ann_id = item.get("announcementId")
        if ann_id is None or ann_id == "":
            ann_id = adjunct_url
        ann_id = str(ann_id)

        announced_at = self._ms_to_datetime(item.get("announcementTime"))

        # 标题中含 <em>...</em> 高亮标签，去除之
        title = (item.get("announcementTitle", "") or "").replace("<em>", "").replace("</em>", "")

        return {
            "announcement_id": ann_id,
            "sec_code": item.get("secCode", "") or "",
            "sec_name": item.get("secName", "") or "",
            "title": title,
            "doc_type": classify_doc_type(title),
            "type_code": item.get("announcementType", "") or "",
            "announced_at": announced_at,
            "adjunct_url": adjunct_url,
            "pdf_url": pdf_url,
            "raw_data": item,
        }

    def download_file(self, url: str, save_dir: str, filename: str | None = None) -> str | None:
        """下载 PDF 到指定目录，返回本地路径（已存在则直接返回）。"""
        if not url:
            return None
        os.makedirs(save_dir, exist_ok=True)

        if filename is None:
            filename = url.rsplit("/", 1)[-1] or "announcement.pdf"
        filepath = os.path.join(save_dir, filename)

        if os.path.exists(filepath):
            return filepath

        try:
            resp = self.session.get(url, timeout=self.timeout)
            resp.raise_for_status()
        except Exception as e:
            print(f"[!] 下载失败 {url}: {e}")
            return None

        with open(filepath, "wb") as f:
            f.write(resp.content)
        return filepath

    # ------------------------------------------------------------------
    # 处理与入库
    # ------------------------------------------------------------------

    def process_items(self, items: list[dict[str, Any]], conn=None) -> tuple[list[dict[str, Any]], int]:
        """规范化每条公告，可选下载 PDF，并写入数据库（去重）。
        返回 (records, items_new)。"""
        total = len(items)

        existing_ids: set[str] = set()
        if conn:
            existing_ids = db.get_existing_ids(conn)
            if existing_ids:
                print(f"[DB] 已有 {len(existing_ids)} 条历史记录，将跳过重复项")

        records: list[dict[str, Any]] = []
        items_new = 0
        items_skipped = 0
        download_count = 0

        for i, item in enumerate(items, 1):
            record = self.parse_announcement(item)
            ann_id = record["announcement_id"]
            records.append(record)

            print(f"[*] ({i}/{total}) {record['sec_code']} {record['sec_name']} "
                  f"- {record['title'][:40]}...")

            if ann_id in existing_ids:
                record["local_path"] = ""
                record["status"] = "skipped"
                items_skipped += 1
                print(f"    [✓] 已入库，跳过")
                continue

            # 下载 PDF 原文
            local_path = ""
            status = "ready"
            if self.download_pdf and record["pdf_url"]:
                pdf_dir = os.path.join(self.output_dir, "pdf")
                fname = f"{record['sec_code']}_{ann_id}.pdf" if record["sec_code"] else f"{ann_id}.pdf"
                # 清理文件名中的非法字符
                fname = fname.replace("/", "_").replace("\\", "_")
                saved = self.download_file(record["pdf_url"], pdf_dir, fname)
                if saved:
                    local_path = saved
                    print(f"    [+] PDF: {saved}")
                    download_count += 1
                    if download_count % self.download_batch == 0:
                        time.sleep(self.download_delay)
                else:
                    status = "failed"

            record["local_path"] = local_path
            record["status"] = status

            if conn:
                try:
                    db.insert_announcement(conn, record, keyword=self.keyword)
                    items_new += 1
                except Exception as db_err:
                    conn.rollback()
                    print(f"    [!] 入库失败: {db_err}")

        print(f"[+] 处理完成: 新增 {items_new} 条，跳过 {items_skipped} 条")
        return records, items_new

    # ------------------------------------------------------------------
    # 输出
    # ------------------------------------------------------------------

    def save_to_json(self, records: list[dict[str, Any]], filename: str | None = None) -> str:
        """将解析结果保存为 JSON 文件，返回文件路径。"""
        if filename is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"cninfo_{self.keyword}_{ts}.json"
            filename = filename.replace("/", "_").replace("\\", "_")

        filepath = os.path.join(self.output_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2, default=str)

        print(f"[+] 结果已保存至: {filepath}")
        return filepath

    def print_records(self, records: list[dict[str, Any]], limit: int = 10) -> None:
        """以易读格式打印前 N 条记录。"""
        show = records[:limit]
        print(f"\n{'='*60}")
        print(f" 巨潮资讯公告 (关键词: {self.keyword}, 显示 {len(show)}/{len(records)} 条)")
        print(f"{'='*60}")
        for i, r in enumerate(show, 1):
            print(f"\n--- [{i}] {r['title']}")
            print(f"    代码:   {r['sec_code']}  简称: {r['sec_name']}")
            print(f"    类别:   {r['doc_type']}")
            print(f"    时间:   {r['announced_at']}")
            print(f"    PDF:    {r['pdf_url']}")

    # ------------------------------------------------------------------
    # 高层接口
    # ------------------------------------------------------------------

    def run(self, conn=None) -> tuple[list[dict[str, Any]], int]:
        """执行完整抓取流程: 检索 → 下载 → 入库 → 保存 → 打印。
        返回 (records, items_new)。"""
        items = self.fetch_all()
        items_new = 0

        if items:
            records, items_new = self.process_items(items, conn=conn)
            self.save_to_json(records)
            self.print_records(records)
            return records, items_new

        print("[!] 未检索到任何公告")
        return [], 0
