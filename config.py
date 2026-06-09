"""巨潮资讯网（cninfo）公告爬虫配置"""

import os
from dotenv import load_dotenv

load_dotenv()

# 巨潮资讯全文检索接口
SEARCH_URL = "https://www.cninfo.com.cn/new/fulltextSearch/full"

# PDF 下载基础域名（拼接 announcement 的 adjunctUrl 即为完整下载地址）
STATIC_BASE_URL = "https://static.cninfo.com.cn/"

# HTTP 请求头
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "X-Requested-With": "XMLHttpRequest",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Origin": "https://www.cninfo.com.cn",
    "Referer": "https://www.cninfo.com.cn/new/fulltextSearch",
}

# 每页返回条数
PAGE_SIZE = 20

# 请求超时（秒）
REQUEST_TIMEOUT = 30

# 重试参数
MAX_RETRIES = 3           # 最大重试次数
RETRY_DELAY = 5           # 重试间隔（秒）

# 分页请求间隔（秒）— 避免触发频率限制
PAGE_DELAY = 1

# 每下载 N 个文件后的延迟（秒）
DOWNLOAD_BATCH = 10       # 每批次文件数
DOWNLOAD_DELAY = 0.5      # 批次间延迟

# 是否下载公告 PDF 原文（True 时会将 PDF 保存到 OUTPUT_DIR）
DOWNLOAD_PDF = os.getenv("CNINFO_DOWNLOAD_PDF", "true").lower() in ("1", "true", "yes")

# 输出目录
# 优先使用环境变量 CRAWLER_OUTPUT_DIR（由 financial_hub 在下载根目录后拼接 source_type 注入），
# 未设置时回退到项目内 output 目录。
OUTPUT_DIR = os.getenv("CRAWLER_OUTPUT_DIR", "output")

# PostgreSQL 数据库配置（financial_hub_postgres 插件，从 .env 读取）
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_USER = os.getenv("POSTGRES_USER", "")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")
POSTGRES_DB = os.getenv("POSTGRES_DB", "financial_hub")

# 爬虫组件名称（用于 financial_hub_postgres 生命周期上报）
COMPONENT_NAME = "cninfo_crawler"
