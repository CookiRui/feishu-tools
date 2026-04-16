#!/usr/bin/env python3
"""fd — 飞书文档 CLI 工具

两种模式:
  浏览器模式（默认）: 以你的身份登录读取，无需创建应用
  API 模式:          通过飞书应用凭证读取（需配置 .env）

用法:
  fd login                         登录（打开浏览器，登录一次即可）
  fd read <url>                    读取文档内容（Markdown）
  fd tree <url> [--depth N]        列出 Wiki 目录树
  fd read-tree <url> [--depth N]   递归读取所有子文档
  fd info <url>                    获取元信息
  fd read-id <document_id>         通过 ID 读取（仅 API 模式）
  fd children <url>                列出直接子节点（仅 API 模式）

  加 --api 使用 API 模式（需 .env 中配置凭证）
"""

import os
import sys
import argparse

if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _use_api(args) -> bool:
    return getattr(args, "api", False)


# ── 浏览器模式命令 ──────────────────────────────────────────

def cmd_login(args):
    """登录飞书（浏览器模式）"""
    from feishu.browser import login
    base = args.base_url or os.getenv("FEISHU_BASE_URL", "https://www.larksuite.com")
    login(base)


def cmd_read(args):
    """读取文档内容"""
    if _use_api(args):
        _cmd_read_api(args)
    else:
        from feishu.browser import read_page_content, has_session
        if not has_session():
            print("尚未登录，请先运行: python fd.py login", file=sys.stderr)
            sys.exit(1)
        title, content = read_page_content(args.url)
        if title:
            print(f"# {title}\n")
        print(content)


def cmd_tree(args):
    """列出 Wiki 目录树"""
    if _use_api(args):
        _cmd_tree_api(args)
    else:
        from feishu.api_browser import get_wiki_tree
        root, _ = get_wiki_tree(args.url)
        if root.title:
            print(f"[D] {root.title}")
        for child in root.children:
            icon = "D" if child.has_child else "F"
            print(f"  [{icon}] {child.title} [{child.obj_type}]")


def cmd_read_tree(args):
    """递归读取 Wiki 子文档"""
    if _use_api(args):
        _cmd_read_tree_api(args)
    else:
        from feishu.api_browser import get_wiki_tree
        from feishu.browser import read_page_content, has_session
        from urllib.parse import urlparse
        if not has_session():
            print("尚未登录，请先运行: python fd.py login", file=sys.stderr)
            sys.exit(1)

        # 先用内部 API 获取子页面列表
        root, _ = get_wiki_tree(args.url)
        parsed = urlparse(args.url)
        origin = f"{parsed.scheme}://{parsed.netloc}"

        # 读取当前页面
        title, content = read_page_content(args.url)
        if title:
            print(f"# {title}\n")
        if content:
            print(content)

        # 逐个读取子页面
        for child in root.children:
            child_url = f"{origin}/wiki/{child.token}"
            print(f"\n## {child.title}\n", file=sys.stderr)
            try:
                _, child_content = read_page_content(child_url)
                print(f"\n## {child.title}\n")
                if child_content:
                    print(child_content)
            except Exception as e:
                print(f"\n## {child.title}\n\n> 读取失败: {e}\n")



def cmd_info(args):
    """获取文档元信息"""
    if _use_api(args):
        _cmd_info_api(args)
    else:
        from feishu.browser import has_session
        if not has_session():
            print("尚未登录，请先运行: python fd.py login", file=sys.stderr)
            sys.exit(1)
        try:
            from feishu.api_browser import get_wiki_tree
            node, _ = get_wiki_tree(args.url)
            print(f"标题:     {node.title}")
            print(f"Token:    {node.token}")
            print(f"类型:     {node.obj_type}")
            print(f"有子节点: {'是' if node.has_child else '否'}")
            print(f"子节点数: {len(node.children)}")
        except Exception:
            from feishu.browser import read_page_content
            title, _ = read_page_content(args.url)
            print(f"标题: {title}")
        print(f"URL:  {args.url}")


# ── API 模式命令 ────────────────────────────────────────────

def _cmd_read_api(args):
    from feishu.url_parser import parse_url
    from feishu.wiki import get_node_info
    from feishu.docx import read_raw_content, read_document_as_markdown

    parsed = parse_url(args.url)
    if parsed.doc_type == "wiki":
        node = get_node_info(parsed.token)
        print(f"<!-- 标题: {node.title} | 类型: {node.obj_type} -->", file=sys.stderr)
        if node.obj_type in ("docx", "doc"):
            print(read_document_as_markdown(node.obj_token))
        else:
            try:
                print(read_raw_content(node.obj_token))
            except Exception as e:
                print(f"类型 {node.obj_type} 暂不支持: {e}", file=sys.stderr)
    else:
        if getattr(args, "raw", False):
            print(read_raw_content(parsed.token))
        else:
            print(read_document_as_markdown(parsed.token))


def _cmd_info_api(args):
    from feishu.url_parser import parse_url
    from feishu.wiki import get_node_info

    parsed = parse_url(args.url)
    if parsed.doc_type == "wiki":
        node = get_node_info(parsed.token)
        print(f"标题:       {node.title}")
        print(f"节点 Token: {node.node_token}")
        print(f"文档 Token: {node.obj_token}")
        print(f"文档类型:   {node.obj_type}")
        print(f"有子节点:   {'是' if node.has_child else '否'}")
        print(f"父节点:     {node.parent_node_token or '(根节点)'}")
    else:
        print(f"文档类型: {parsed.doc_type}")
        print(f"Token:    {parsed.token}")


def _cmd_tree_api(args):
    from feishu.url_parser import parse_url
    from feishu.wiki import get_space_id, walk_tree, WikiNode

    parsed = parse_url(args.url)
    if parsed.doc_type != "wiki":
        print("tree 仅支持 Wiki 页面", file=sys.stderr)
        sys.exit(1)

    space_id = get_space_id(parsed.token)
    root = walk_tree(space_id, parsed.token, depth=args.depth)

    def _print(node: WikiNode, indent: int = 0):
        prefix = "  " * indent
        icon = "D" if node.has_child else "F"
        print(f"{prefix}[{icon}] {node.title} [{node.obj_type}]")
        for c in node.children:
            _print(c, indent + 1)

    _print(root)


def _cmd_read_tree_api(args):
    from feishu.url_parser import parse_url
    from feishu.wiki import get_node_info, get_space_id, list_children
    from feishu.docx import read_document_as_markdown

    parsed = parse_url(args.url)
    if parsed.doc_type != "wiki":
        print("read-tree 仅支持 Wiki 页面", file=sys.stderr)
        sys.exit(1)

    space_id = get_space_id(parsed.token)
    node = get_node_info(parsed.token)

    def _read(node, depth, cur=0):
        h = "#" * (cur + 1)
        if node.obj_type in ("docx", "doc"):
            print(f"\n{h} {node.title}\n")
            try:
                print(read_document_as_markdown(node.obj_token))
            except Exception as e:
                print(f"> 读取失败: {e}\n")
        else:
            print(f"\n{h} {node.title} [{node.obj_type}]\n")

        if node.has_child and cur < depth:
            for child in list_children(space_id, node.node_token):
                _read(child, depth, cur + 1)

    _read(node, args.depth)


def cmd_read_id(args):
    """通过 ID 读取（仅 API 模式）"""
    from feishu.docx import read_raw_content, read_document_as_markdown
    if getattr(args, "raw", False):
        print(read_raw_content(args.document_id))
    else:
        print(read_document_as_markdown(args.document_id))


def cmd_children(args):
    """列出直接子节点（仅 API 模式）"""
    from feishu.url_parser import parse_url
    from feishu.wiki import get_space_id, list_children

    parsed = parse_url(args.url)
    if parsed.doc_type != "wiki":
        print("children 仅支持 Wiki 页面", file=sys.stderr)
        sys.exit(1)

    space_id = get_space_id(parsed.token)
    children = list_children(space_id, parsed.token)

    if not children:
        print("(无子节点)")
        return

    for i, child in enumerate(children, 1):
        icon = "D" if child.has_child else "F"
        print(f"{i}. [{icon}] {child.title} [{child.obj_type}] (token: {child.node_token})")


# ── 主入口 ──────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="fd",
        description="飞书文档 CLI — 以你的身份读取飞书/Lark 文档和知识库",
    )
    parser.add_argument("--api", action="store_true",
                        help="使用 API 模式（需 .env 配置凭证）")
    sub = parser.add_subparsers(dest="command", help="子命令")

    # login
    p_login = sub.add_parser("login", help="登录飞书（浏览器弹窗，登录一次即可）")
    p_login.add_argument("--base-url", default=None,
                         help="飞书域名（默认 miaoworlds.sg.larksuite.com）")
    p_login.set_defaults(func=cmd_login)

    # read
    p_read = sub.add_parser("read", help="读取文档内容（Markdown）")
    p_read.add_argument("url", help="飞书文档 URL")
    p_read.add_argument("--raw", action="store_true", help="纯文本输出")
    p_read.set_defaults(func=cmd_read)

    # read-id
    p_rid = sub.add_parser("read-id", help="通过文档 ID 读取（仅 API 模式）")
    p_rid.add_argument("document_id", help="文档 ID")
    p_rid.add_argument("--raw", action="store_true")
    p_rid.set_defaults(func=cmd_read_id)

    # info
    p_info = sub.add_parser("info", help="获取文档元信息")
    p_info.add_argument("url", help="飞书文档 URL")
    p_info.set_defaults(func=cmd_info)

    # tree
    p_tree = sub.add_parser("tree", help="列出 Wiki 目录树")
    p_tree.add_argument("url", help="Wiki 页面 URL")
    p_tree.add_argument("--depth", type=int, default=3, help="遍历深度（默认 3）")
    p_tree.set_defaults(func=cmd_tree)

    # children
    p_ch = sub.add_parser("children", help="列出直接子节点（仅 API 模式）")
    p_ch.add_argument("url", help="Wiki 页面 URL")
    p_ch.set_defaults(func=cmd_children)

    # read-tree
    p_rt = sub.add_parser("read-tree", help="递归读取所有子文档")
    p_rt.add_argument("url", help="Wiki 页面 URL")
    p_rt.add_argument("--depth", type=int, default=3, help="遍历深度（默认 3）")
    p_rt.set_defaults(func=cmd_read_tree)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
