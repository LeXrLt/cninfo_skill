-- 巨潮资讯网（cninfo）公告爬虫数据表
-- 用于记录每条抓取到的公告，支持断点续传和去重

CREATE TABLE IF NOT EXISTS cninfo_announcements (
    id              SERIAL PRIMARY KEY,
    announcement_id VARCHAR(64)     NOT NULL,
    sec_code        VARCHAR(20)     NOT NULL DEFAULT '',
    sec_name        VARCHAR(200)    NOT NULL DEFAULT '',
    title           VARCHAR(1000)   NOT NULL DEFAULT '',
    doc_type        VARCHAR(50)     NOT NULL DEFAULT '其他公告',
    type_code       VARCHAR(200)    NOT NULL DEFAULT '',
    keyword         VARCHAR(200)    NOT NULL DEFAULT '',
    announced_at    TIMESTAMPTZ     DEFAULT NULL,
    adjunct_url     VARCHAR(1000)   NOT NULL DEFAULT '',
    pdf_url         VARCHAR(1000)   NOT NULL DEFAULT '',
    local_path      VARCHAR(1000)   NOT NULL DEFAULT '',
    status          VARCHAR(50)     NOT NULL DEFAULT 'pending',
    raw_data        JSONB           NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_cninfo_announcement_id UNIQUE (announcement_id)
);

-- 迁移：为已存在的旧表补充列（幂等）
ALTER TABLE cninfo_announcements ADD COLUMN IF NOT EXISTS doc_type VARCHAR(50) NOT NULL DEFAULT '其他公告';
ALTER TABLE cninfo_announcements ADD COLUMN IF NOT EXISTS type_code VARCHAR(200) NOT NULL DEFAULT '';

-- 索引
CREATE INDEX IF NOT EXISTS idx_cninfo_sec_code
    ON cninfo_announcements (sec_code);
CREATE INDEX IF NOT EXISTS idx_cninfo_doc_type
    ON cninfo_announcements (doc_type);
CREATE INDEX IF NOT EXISTS idx_cninfo_keyword
    ON cninfo_announcements (keyword);
CREATE INDEX IF NOT EXISTS idx_cninfo_status
    ON cninfo_announcements (status);
CREATE INDEX IF NOT EXISTS idx_cninfo_announced
    ON cninfo_announcements (announced_at DESC);
