"""Wiki 知识库操作：获取节点信息、列出子节点"""

from __future__ import annotations
from dataclasses import dataclass, field

import lark_oapi as lark
from lark_oapi.api.wiki.v2 import (
    GetNodeSpaceRequest,
    ListSpaceNodeRequest,
)
from .client import get_client


@dataclass
class WikiNode:
    node_token: str
    obj_token: str  # 实际文档 token（用于读取内容）
    obj_type: str  # doc / docx / sheet / bitable / ...
    title: str
    has_child: bool
    parent_node_token: str = ""
    children: list["WikiNode"] = field(default_factory=list)


def get_node_info(wiki_token: str) -> WikiNode:
    """通过 wiki token 获取节点信息（含 obj_token 和 obj_type）"""
    client = get_client()
    req = GetNodeSpaceRequest.builder().token(wiki_token).build()
    resp = client.wiki.v2.space.get_node(req)

    if not resp.success():
        raise RuntimeError(
            f"获取 Wiki 节点失败: [{resp.code}] {resp.msg}"
        )

    node = resp.data.node
    return WikiNode(
        node_token=node.node_token,
        obj_token=node.obj_token,
        obj_type=node.obj_type,
        title=node.title,
        has_child=node.has_child,
        parent_node_token=node.parent_node_token or "",
    )


def list_children(space_id: str, parent_node_token: str) -> list[WikiNode]:
    """列出指定节点的子节点"""
    client = get_client()
    nodes: list[WikiNode] = []
    page_token = ""

    while True:
        req_builder = (
            ListSpaceNodeRequest.builder()
            .space_id(space_id)
            .parent_node_token(parent_node_token)
            .page_size(50)
        )
        if page_token:
            req_builder = req_builder.page_token(page_token)

        resp = client.wiki.v2.space_node.list(req_builder.build())
        if not resp.success():
            raise RuntimeError(
                f"列出子节点失败: [{resp.code}] {resp.msg}"
            )

        if resp.data.items:
            for item in resp.data.items:
                nodes.append(WikiNode(
                    node_token=item.node_token,
                    obj_token=item.obj_token,
                    obj_type=item.obj_type,
                    title=item.title,
                    has_child=item.has_child,
                    parent_node_token=item.parent_node_token or "",
                ))

        if not resp.data.has_more:
            break
        page_token = resp.data.page_token

    return nodes


def get_space_id(wiki_token: str) -> str:
    """通过 wiki token 获取所在 space_id"""
    client = get_client()
    req = GetNodeSpaceRequest.builder().token(wiki_token).build()
    resp = client.wiki.v2.space.get_node(req)
    if not resp.success():
        raise RuntimeError(f"获取 space_id 失败: [{resp.code}] {resp.msg}")
    return resp.data.node.space_id


def walk_tree(space_id: str, root_token: str, depth: int = 3) -> WikiNode:
    """递归遍历 Wiki 子树（限制深度）"""
    node = get_node_info(root_token)
    if depth <= 0 or not node.has_child:
        return node

    children = list_children(space_id, root_token)
    for child in children:
        if child.has_child and depth > 1:
            child_full = walk_tree(space_id, child.node_token, depth - 1)
            child.children = child_full.children
        node.children.append(child)

    return node
