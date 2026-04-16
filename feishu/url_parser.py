"""解析飞书/Lark URL，提取 token 和文档类型"""

import re
from dataclasses import dataclass

# 支持的 URL 模式
# wiki:  https://xxx.feishu.cn/wiki/ABC123
# docx:  https://xxx.feishu.cn/docx/ABC123
# docs:  https://xxx.feishu.cn/docs/ABC123  (旧版)
# sheet: https://xxx.feishu.cn/sheets/ABC123
_URL_PATTERN = re.compile(
    r"https?://[^/]+\.(feishu\.cn|larksuite\.com)/(wiki|docx|docs|sheets)/([A-Za-z0-9_-]+)"
)


@dataclass
class FeishuURL:
    doc_type: str  # wiki, docx, docs, sheets
    token: str
    raw_url: str


def parse_url(url: str) -> FeishuURL:
    """从 URL 中提取文档类型和 token"""
    # 去掉 query string
    clean = url.split("?")[0].rstrip("/")
    m = _URL_PATTERN.search(clean)
    if not m:
        raise ValueError(
            f"无法解析飞书 URL: {url}\n"
            "支持格式：https://xxx.feishu.cn/wiki/TOKEN 或 https://xxx.larksuite.com/docx/TOKEN"
        )
    return FeishuURL(doc_type=m.group(2), token=m.group(3), raw_url=url)
