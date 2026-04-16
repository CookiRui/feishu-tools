"""通过保存的浏览器 cookies 调用飞书内部 API — 最可靠的方式"""

from __future__ import annotations

import json
import re
import requests
from pathlib import Path
from urllib.parse import urlparse
from dataclasses import dataclass, field

_STATE_DIR = Path(__file__).resolve().parent.parent / ".state"
_STATE_FILE = _STATE_DIR / "browser_state.json"


def _get_cookies(domain_filter: str = "larksuite.com") -> dict[str, str]:
    """从保存的浏览器状态中提取 cookies"""
    if not _STATE_FILE.exists():
        raise RuntimeError(
            "尚未登录，请先运行: python fd.py login"
        )
    state = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
    return {
        c["name"]: c["value"]
        for c in state.get("cookies", [])
        if domain_filter in c.get("domain", "")
    }


def _parse_origin(url: str) -> str:
    """从 URL 提取 origin (scheme + host)"""
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def _extract_token(url: str) -> str:
    """从 URL 提取 wiki/docx token"""
    m = re.search(r'/(wiki|docx|docs)/([A-Za-z0-9_-]+)', url)
    if not m:
        raise ValueError(f"无法从 URL 提取 token: {url}")
    return m.group(2)


@dataclass
class WikiNode:
    token: str
    title: str
    obj_type: str = ""
    has_child: bool = False
    children: list["WikiNode"] = field(default_factory=list)


def get_wiki_tree(url: str) -> tuple[WikiNode, list[WikiNode]]:
    """
    获取 Wiki 页面的树结构。
    返回 (当前节点, 所有子节点的扁平列表)
    """
    origin = _parse_origin(url)
    token = _extract_token(url)
    domain_filter = urlparse(url).netloc.split(".")[-2] + "." + urlparse(url).netloc.split(".")[-1]
    cookies = _get_cookies(domain_filter)

    resp = requests.get(
        f"{origin}/space/api/wiki/v2/tree/get_info",
        params={"token": token},
        cookies=cookies,
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()

    if data.get("code") != 0:
        msg = data.get("msg", "")
        if any(kw in msg.lower() for kw in ("auth", "login", "session", "token", "expire")):
            raise RuntimeError(
                f"登录态已过期，请重新运行: python fd.py login\n原始错误: {msg}"
            )
        raise RuntimeError(f"API 错误: [{data.get('code')}] {msg}")

    tree = data["data"]["tree"]
    nodes_map = tree.get("nodes", {})
    root_list = tree.get("root_list", [])
    child_map = tree.get("child_map", {})
    root_token = tree.get("root_token", "")

    # 构建节点对象
    all_nodes = []
    for node_token, info in nodes_map.items():
        if isinstance(info, dict):
            all_nodes.append(WikiNode(
                token=node_token,
                title=info.get("title", ""),
                obj_type=_obj_type_name(info.get("obj_type", "")),
                has_child=bool(info.get("has_child", False)),
            ))

    # 当前节点
    current = WikiNode(token=token, title="", has_child=bool(root_list))
    # 尝试从 nodes_map 找标题
    for n in all_nodes:
        if n.token == token:
            current = n
            break

    # 如果 current 不在 nodes_map 里（通常是目录页），用 root_token 的子节点
    children = []
    child_tokens = root_list if root_list else child_map.get(root_token, [])
    for ct in child_tokens:
        for n in all_nodes:
            if n.token == ct:
                children.append(n)
                break
        else:
            children.append(WikiNode(token=ct, title=f"(token: {ct})"))

    current.children = children
    return current, all_nodes


def get_doc_content(url: str) -> tuple[str, str]:
    """
    获取文档内容（通过内部 API）。
    返回 (title, content_text)
    """
    origin = _parse_origin(url)
    token = _extract_token(url)
    domain_filter = urlparse(url).netloc.split(".")[-2] + "." + urlparse(url).netloc.split(".")[-1]
    cookies = _get_cookies(domain_filter)

    # 先获取节点信息（对 wiki 页面，需要知道 obj_token）
    info_resp = requests.get(
        f"{origin}/space/api/wiki/v2/tree/get_info",
        params={"token": token},
        cookies=cookies,
        timeout=15,
    )

    obj_token = token
    title = ""
    if info_resp.status_code == 200:
        info_data = info_resp.json()
        if info_data.get("code") == 0:
            nodes = info_data["data"]["tree"].get("nodes", {})
            for _, v in nodes.items():
                if isinstance(v, dict) and v.get("wiki_token") == token:
                    obj_token = v.get("obj_token", token)
                    title = v.get("title", "")
                    break

    # 获取文档内容
    content_resp = requests.get(
        f"{origin}/space/api/box/stream/download/all_in_one/",
        params={
            "type": "docx",
            "token": obj_token,
        },
        cookies=cookies,
        timeout=15,
    )

    if content_resp.status_code == 200:
        try:
            content_data = content_resp.json()
            # 尝试从响应中提取文本
            if isinstance(content_data, dict) and content_data.get("code") == 0:
                return title, json.dumps(content_data.get("data", {}), ensure_ascii=False, indent=2)
        except Exception:
            pass

    return title, ""


def _obj_type_name(obj_type) -> str:
    """将 obj_type 数字转为可读名称"""
    type_map = {
        "2": "shortcut",
        "3": "collection",
        "8": "doc",
        "12": "sheet",
        "15": "bitable",
        "16": "mindnote",
        "22": "docx",
        "30": "slides",
    }
    return type_map.get(str(obj_type), str(obj_type))
