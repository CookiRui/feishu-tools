# feishu-tools

以用户身份读取飞书/Lark 文档和知识库，输出 Markdown。无需创建飞书应用。

## 架构

两种模式共存：

- **浏览器模式**（默认）：`browser.py` 用 Playwright 登录保存 session，`api_browser.py` 用 cookies 调飞书内部 API 获取目录树，`browser.py` 渲染页面提取正文
- **API 模式**（`--api`）：`client.py` + `wiki.py` + `docx.py` 通过 lark-oapi SDK 调开放平台 API

## 核心命令

```bash
python fd.py login                     # 浏览器登录
python fd.py read <url>                # 读取文档（Markdown）
python fd.py tree <url>                # Wiki 目录树
python fd.py read-tree <url>           # 递归读取所有子文档
python fd.py info <url>                # 文档元信息
```

## 关键文件

| 文件                  | 职责                                                 |
|-----------------------|------------------------------------------------------|
| `fd.py`               | CLI 入口，路由浏览器/API 模式                        |
| `feishu/browser.py`   | Playwright 登录 + 页面 DOM 提取 Markdown             |
| `feishu/api_browser.py` | 用保存的 cookies 调飞书内部 API（目录树、节点信息） |
| `feishu/client.py`    | lark-oapi SDK 客户端封装（仅 API 模式）              |
| `feishu/wiki.py`      | Wiki 知识库节点操作（仅 API 模式）                   |
| `feishu/docx.py`      | 文档 Block 结构 → Markdown 转换（仅 API 模式）      |
| `feishu/url_parser.py`| 飞书 URL 解析，提取 doc_type 和 token                |
| `feishu/config.py`    | .env 配置读取（仅 API 模式）                         |

## 环境变量

| 变量              | 说明                         | 必填 |
|-------------------|------------------------------|------|
| `FEISHU_BASE_URL` | 飞书域名（login 默认值）     | 否   |
| `FEISHU_APP_ID`   | 飞书应用 ID（API 模式）      | API  |
| `FEISHU_APP_SECRET`| 飞书应用 Secret（API 模式） | API  |
| `FEISHU_DOMAIN`   | 开放平台域名（API 模式）     | 否   |
