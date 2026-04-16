"""读取飞书文档内容并转为 Markdown"""

from __future__ import annotations

import lark_oapi as lark
from lark_oapi.api.docx.v1 import (
    RawContentDocumentRequest,
    ListDocumentBlockRequest,
)
from .client import get_client


def read_raw_content(document_id: str) -> str:
    """读取文档纯文本内容（无格式，快速）"""
    client = get_client()
    req = (
        RawContentDocumentRequest.builder()
        .document_id(document_id)
        .build()
    )
    resp = client.docx.v1.document.raw_content(req)
    if not resp.success():
        raise RuntimeError(
            f"读取文档内容失败: [{resp.code}] {resp.msg}"
        )
    return resp.data.content


def read_blocks(document_id: str) -> list[dict]:
    """读取文档的所有 Block（结构化）"""
    client = get_client()
    blocks = []
    page_token = ""

    while True:
        req_builder = (
            ListDocumentBlockRequest.builder()
            .document_id(document_id)
            .page_size(500)
            .document_revision_id(-1)
        )
        if page_token:
            req_builder = req_builder.page_token(page_token)

        resp = client.docx.v1.document_block.list(req_builder.build())
        if not resp.success():
            raise RuntimeError(
                f"读取文档 blocks 失败: [{resp.code}] {resp.msg}"
            )

        if resp.data.items:
            blocks.extend(resp.data.items)

        if not resp.data.has_more:
            break
        page_token = resp.data.page_token

    return blocks


# Block type 常量
_BLOCK_TYPE_PAGE = 1
_BLOCK_TYPE_TEXT = 2
_BLOCK_TYPE_HEADING1 = 3
_BLOCK_TYPE_HEADING2 = 4
_BLOCK_TYPE_HEADING3 = 5
_BLOCK_TYPE_HEADING4 = 6
_BLOCK_TYPE_HEADING5 = 7
_BLOCK_TYPE_HEADING6 = 8
_BLOCK_TYPE_HEADING7 = 9
_BLOCK_TYPE_HEADING8 = 10
_BLOCK_TYPE_HEADING9 = 11
_BLOCK_TYPE_BULLET = 12
_BLOCK_TYPE_ORDERED = 13
_BLOCK_TYPE_CODE = 14
_BLOCK_TYPE_QUOTE = 15
_BLOCK_TYPE_TODO = 17
_BLOCK_TYPE_DIVIDER = 22
_BLOCK_TYPE_IMAGE = 27
_BLOCK_TYPE_TABLE = 34
_BLOCK_TYPE_TABLE_CELL = 35
_BLOCK_TYPE_CALLOUT = 40

_HEADING_PREFIX = {
    _BLOCK_TYPE_HEADING1: "# ",
    _BLOCK_TYPE_HEADING2: "## ",
    _BLOCK_TYPE_HEADING3: "### ",
    _BLOCK_TYPE_HEADING4: "#### ",
    _BLOCK_TYPE_HEADING5: "##### ",
    _BLOCK_TYPE_HEADING6: "###### ",
    _BLOCK_TYPE_HEADING7: "###### ",  # MD 最多 6 级
    _BLOCK_TYPE_HEADING8: "###### ",
    _BLOCK_TYPE_HEADING9: "###### ",
}


def _extract_text_from_elements(elements) -> str:
    """从 TextElement 列表提取文本"""
    if not elements:
        return ""
    parts = []
    for el in elements:
        if hasattr(el, "text_run") and el.text_run:
            content = el.text_run.content or ""
            style = el.text_run.text_element_style
            if style:
                if style.bold:
                    content = f"**{content}**"
                if style.italic:
                    content = f"*{content}*"
                if style.strikethrough:
                    content = f"~~{content}~~"
                if style.inline_code:
                    content = f"`{content}`"
                if hasattr(style, "link") and style.link and style.link.url:
                    content = f"[{content}]({style.link.url})"
            parts.append(content)
        elif hasattr(el, "mention_doc") and el.mention_doc:
            title = el.mention_doc.title or "文档"
            parts.append(f"[{title}]")
    return "".join(parts)


def _get_block_text(block) -> str:
    """从 block 中提取文本内容"""
    # 不同类型的 block 文本字段名不同
    for attr_name in ["text", "heading1", "heading2", "heading3", "heading4",
                      "heading5", "heading6", "heading7", "heading8", "heading9",
                      "bullet", "ordered", "code", "quote", "todo", "callout"]:
        obj = getattr(block, attr_name, None)
        if obj and hasattr(obj, "elements"):
            return _extract_text_from_elements(obj.elements)
    return ""


def blocks_to_markdown(blocks: list) -> str:
    """将飞书 Block 列表转换为 Markdown"""
    lines: list[str] = []

    for block in blocks:
        bt = block.block_type

        if bt == _BLOCK_TYPE_PAGE:
            # 页面根节点，跳过
            continue

        elif bt in _HEADING_PREFIX:
            text = _get_block_text(block)
            lines.append(f"{_HEADING_PREFIX[bt]}{text}")
            lines.append("")

        elif bt == _BLOCK_TYPE_TEXT:
            text = _get_block_text(block)
            lines.append(text)
            lines.append("")

        elif bt == _BLOCK_TYPE_BULLET:
            text = _get_block_text(block)
            lines.append(f"- {text}")

        elif bt == _BLOCK_TYPE_ORDERED:
            text = _get_block_text(block)
            lines.append(f"1. {text}")

        elif bt == _BLOCK_TYPE_CODE:
            text = _get_block_text(block)
            lang = ""
            if hasattr(block, "code") and block.code:
                style = getattr(block.code, "style", None)
                if style and hasattr(style, "language"):
                    lang = str(style.language) if style.language else ""
            lines.append(f"```{lang}")
            lines.append(text)
            lines.append("```")
            lines.append("")

        elif bt == _BLOCK_TYPE_QUOTE:
            text = _get_block_text(block)
            lines.append(f"> {text}")
            lines.append("")

        elif bt == _BLOCK_TYPE_TODO:
            text = _get_block_text(block)
            done = False
            if hasattr(block, "todo") and block.todo:
                style = getattr(block.todo, "style", None)
                if style and hasattr(style, "done"):
                    done = style.done
            marker = "[x]" if done else "[ ]"
            lines.append(f"- {marker} {text}")

        elif bt == _BLOCK_TYPE_DIVIDER:
            lines.append("---")
            lines.append("")

        elif bt == _BLOCK_TYPE_IMAGE:
            lines.append("![image](飞书图片)")
            lines.append("")

        elif bt == _BLOCK_TYPE_CALLOUT:
            text = _get_block_text(block)
            lines.append(f"> **Note:** {text}")
            lines.append("")

        else:
            # 未知 block 类型，尝试提取文本
            text = _get_block_text(block)
            if text:
                lines.append(text)
                lines.append("")

    return "\n".join(lines)


def read_document_as_markdown(document_id: str) -> str:
    """读取飞书文档并转为 Markdown（完整版）"""
    blocks = read_blocks(document_id)
    return blocks_to_markdown(blocks)
