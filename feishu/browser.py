"""基于 Playwright 的飞书文档读取 — 以用户身份登录，无需应用凭证"""

from __future__ import annotations

import json
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, Browser, BrowserContext

# Session 存储路径
_STATE_DIR = Path(__file__).resolve().parent.parent / ".state"
_STATE_FILE = _STATE_DIR / "browser_state.json"


def _ensure_state_dir():
    _STATE_DIR.mkdir(exist_ok=True)
    gitignore = _STATE_DIR / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("*\n")


def has_session() -> bool:
    """检查是否已有保存的登录态"""
    return _STATE_FILE.exists()


def login(base_url: str = "https://miaoworlds.sg.larksuite.com"):
    """打开浏览器让用户登录，自动检测登录成功后保存 session"""
    _ensure_state_dir()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        # 打开飞书主页触发登录
        page.goto(base_url)
        print("浏览器已打开，请在浏览器中完成登录...")
        print("登录成功后会自动保存 session（等待最多 120 秒）...")

        # 自动检测：等待 URL 不再是登录页
        for _ in range(120):
            current = page.url
            if "accounts" not in current and "login" not in current:
                break
            time.sleep(1)
        else:
            print("等待超时，请重试。", flush=True)
            browser.close()
            return

        # 多等几秒让 cookies 完全写入
        time.sleep(3)

        # 保存浏览器状态（cookies + localStorage）
        state = context.storage_state()
        _STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"登录成功! Session 已保存到 {_STATE_FILE}")

        browser.close()


def _create_context(playwright) -> tuple[Browser, BrowserContext]:
    """创建带已保存 session 的浏览器上下文"""
    if not has_session():
        raise RuntimeError(
            "尚未登录，请先运行: python fd.py login\n"
            "这会打开浏览器让你登录一次，之后就可以免登录读取文档。"
        )

    browser = playwright.chromium.launch(headless=True)
    context = browser.new_context(storage_state=str(_STATE_FILE))
    return browser, context


def read_page_content(url: str) -> tuple[str, str]:
    """
    用浏览器加载飞书页面，提取文档内容。
    返回 (title, markdown_content)
    """
    with sync_playwright() as p:
        browser, context = _create_context(p)
        page = context.new_page()

        try:
            page.goto(url, wait_until="networkidle", timeout=30000)

            # 飞书文档正文区域选择器（按优先级）
            selectors = [
                '.suite-body',                        # wiki 页面正文区
                '[data-testid="doc-editor"]',         # 新版 docx 编辑器
                '.lark-editor',                       # 编辑器区域
                '.app-main.main__content',            # 主内容区 fallback
            ]

            content_el = None
            for sel in selectors:
                try:
                    page.wait_for_selector(sel, timeout=5000)
                    content_el = page.query_selector(sel)
                    if content_el:
                        break
                except Exception:
                    continue

            # 获取标题
            title = page.title() or ""
            for suffix in [" - Feishu", " - 飞书", " - Lark", " - Lark Docs"]:
                if title.endswith(suffix):
                    title = title[:-len(suffix)]
            # 清理标题中的零宽字符
            import re as _re
            title = _re.sub(r'[\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff]', '', title).strip()

            # 用 JS 从正文区域提取干净的 Markdown
            markdown = page.evaluate("""(sel) => {
                const el = sel ? document.querySelector(sel) : document.body;
                if (!el) return '';

                // 飞书 UI 噪音关键词，出现则跳过该节点
                const NOISE = [
                    '快速插入内容', '新建子页面', '添加图标', '添加封面',
                    '更多模板', '评论（', '上传日志', '联系客服',
                    '功能更新', '帮助中心', '效率指南', '会议记录',
                    '待办清单', '工作周报', '项目规划', '隐藏'
                ];

                function isNoise(text) {
                    const t = text.trim();
                    if (!t) return true;
                    return NOISE.some(n => t.includes(n));
                }

                function extractMd(node, depth) {
                    if (node.nodeType === 3) {
                        return node.textContent || '';
                    }
                    if (node.nodeType !== 1) return '';

                    const tag = node.tagName.toLowerCase();
                    const cls = (typeof node.className === 'string') ? node.className : '';

                    // 跳过隐藏元素和已知 UI 组件
                    const style = window.getComputedStyle(node);
                    if (style.display === 'none' || style.visibility === 'hidden') return '';
                    if (cls.includes('navigation-bar') || cls.includes('help-block') ||
                        cls.includes('comment') || cls.includes('template') ||
                        cls.includes('popover') || cls.includes('tooltip') ||
                        cls.includes('sidebar') || cls.includes('skeleton') ||
                        tag === 'button' || tag === 'input' || tag === 'textarea') {
                        return '';
                    }

                    // 检查整个节点文本是否为噪音
                    const fullText = (node.innerText || '').trim();
                    if (fullText.length < 30 && isNoise(fullText)) return '';

                    const kids = Array.from(node.childNodes).map(c => extractMd(c, depth)).join('');

                    // 标题 h1-h6
                    const hMatch = tag.match(/^h([1-6])$/);
                    if (hMatch) {
                        const level = parseInt(hMatch[1]);
                        const text = kids.trim();
                        return text ? ('\\n' + '#'.repeat(level) + ' ' + text + '\\n\\n') : '';
                    }

                    if (tag === 'p') {
                        const text = kids.trim();
                        if (!text) return '\\n';
                        if (node.closest('li')) return text;
                        return text + '\\n\\n';
                    }

                    if (tag === 'ul') {
                        return '\\n' + Array.from(node.children).map(li => {
                            const t = extractMd(li, depth + 1).trim();
                            return t ? ('  '.repeat(depth) + '- ' + t) : '';
                        }).filter(Boolean).join('\\n') + '\\n\\n';
                    }
                    if (tag === 'ol') {
                        let idx = 0;
                        return '\\n' + Array.from(node.children).map(li => {
                            const t = extractMd(li, depth + 1).trim();
                            if (!t) return '';
                            idx++;
                            return '  '.repeat(depth) + idx + '. ' + t;
                        }).filter(Boolean).join('\\n') + '\\n\\n';
                    }
                    if (tag === 'li') return kids;

                    if (tag === 'strong' || tag === 'b') return kids ? ('**' + kids + '**') : '';
                    if (tag === 'em' || tag === 'i') return kids ? ('*' + kids + '*') : '';
                    if (tag === 'code' && !node.closest('pre')) return kids ? ('`' + kids + '`') : '';
                    if (tag === 'del' || tag === 's') return kids ? ('~~' + kids + '~~') : '';

                    if (tag === 'a') {
                        const href = node.getAttribute('href') || '';
                        const text = kids.trim();
                        return text ? ('[' + text + '](' + href + ')') : '';
                    }

                    if (tag === 'img') {
                        const alt = node.getAttribute('alt') || 'image';
                        return '![' + alt + ']';
                    }

                    if (tag === 'pre') {
                        const codeEl = node.querySelector('code');
                        const text = codeEl ? codeEl.textContent : kids;
                        return '\\n```\\n' + text + '\\n```\\n\\n';
                    }

                    if (tag === 'blockquote') {
                        const text = kids.trim();
                        return text ? ('\\n> ' + text.replace(/\\n/g, '\\n> ') + '\\n\\n') : '';
                    }

                    if (tag === 'hr') return '\\n---\\n\\n';
                    if (tag === 'br') return '\\n';

                    if (tag === 'table') {
                        const rows = Array.from(node.querySelectorAll('tr'));
                        if (!rows.length) return '';
                        let tbl = '\\n';
                        rows.forEach((row, ri) => {
                            const cells = Array.from(row.querySelectorAll('th, td'));
                            tbl += '| ' + cells.map(c => (c.textContent || '').trim()).join(' | ') + ' |\\n';
                            if (ri === 0) {
                                tbl += '| ' + cells.map(() => '---').join(' | ') + ' |\\n';
                            }
                        });
                        return tbl + '\\n';
                    }

                    return kids;
                }

                return extractMd(el, 0);
            }""", selectors[selectors.index(next(s for s in selectors if page.query_selector(s)))] if content_el else None)

            # 清理：零宽字符 + 多余空行
            import re as _re
            markdown = _re.sub(r'[\u200b-\u200f\u2028-\u202f\u2060-\u206f\ufeff]', '', markdown)
            lines = markdown.split('\n')
            cleaned = []
            prev_empty = False
            for line in lines:
                is_empty = not line.strip()
                if is_empty and prev_empty:
                    continue
                cleaned.append(line)
                prev_empty = is_empty

            return title, '\n'.join(cleaned).strip()

        finally:
            browser.close()


