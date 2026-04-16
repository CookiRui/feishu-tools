# feishu-tools

以你的身份读取飞书/Lark 文档和 Wiki 知识库，输出 Markdown。**无需创建飞书应用**。

## 功能

- **浏览器登录** — 用你自己的账号登录一次，之后免登录读取
- **文档读取** — 将飞书文档转为干净的 Markdown
- **Wiki 目录树** — 列出知识库的完整目录结构
- **批量读取** — 递归读取 Wiki 下所有子文档
- **API 模式** — 也支持通过飞书应用凭证访问（可选）

## 安装

```bash
git clone https://github.com/patchescamerababy/feishu-tools.git
cd feishu-tools
pip install -r requirements.txt
playwright install chromium
```

## 快速开始

### 1. 登录（仅首次）

```bash
python fd.py login
# 或指定域名
python fd.py login --base-url https://your-company.feishu.cn
```

弹出浏览器，登录飞书后自动保存 session。

### 2. 读取文档

```bash
# 读取单个文档
python fd.py read https://xxx.feishu.cn/wiki/ABC123

# 查看 Wiki 目录树
python fd.py tree https://xxx.feishu.cn/wiki/ABC123

# 递归读取所有子文档
python fd.py read-tree https://xxx.feishu.cn/wiki/ABC123

# 获取文档元信息
python fd.py info https://xxx.feishu.cn/wiki/ABC123
```

## 全部命令

| 命令                          | 说明                       | 模式       |
|-------------------------------|----------------------------|------------|
| `fd.py login`                 | 浏览器登录，保存 session   | 浏览器     |
| `fd.py read <url>`            | 读取文档内容（Markdown）   | 浏览器/API |
| `fd.py tree <url>`            | 列出 Wiki 子页面           | 浏览器/API |
| `fd.py read-tree <url>`       | 递归读取所有子文档         | 浏览器/API |
| `fd.py info <url>`            | 获取文档元信息             | 浏览器/API |
| `fd.py read-id <id>`          | 通过文档 ID 读取           | 仅 API     |
| `fd.py children <url>`        | 列出直接子节点             | 仅 API     |

加 `--api` 切换到 API 模式（需配置 `.env`）。

## 支持的 URL 格式

- `https://xxx.feishu.cn/wiki/TOKEN` — Wiki 页面（国内版）
- `https://xxx.feishu.cn/docx/TOKEN` — 独立文档（国内版）
- `https://xxx.larksuite.com/wiki/TOKEN` — Wiki 页面（国际版 Lark）
- `https://xxx.larksuite.com/docx/TOKEN` — 独立文档（国际版 Lark）

## API 模式（可选）

如果你有飞书自建应用的凭证，可以使用 API 模式获得更稳定的访问：

1. 复制 `.env.example` 为 `.env`，填入 App ID 和 App Secret
2. 在飞书开放平台为应用添加 `wiki:wiki:readonly` 和 `docx:document:readonly` 权限
3. 在知识空间中将应用添加为成员
4. 使用 `--api` 参数调用

## 项目结构

```
feishu-tools/
├── fd.py                # CLI 入口
├── feishu/
│   ├── browser.py       # Playwright 浏览器登录 + 页面内容提取
│   ├── api_browser.py   # 通过 cookies 调飞书内部 API（目录树/子节点）
│   ├── client.py        # lark-oapi SDK 客户端（API 模式）
│   ├── config.py        # .env 配置读取（API 模式）
│   ├── url_parser.py    # URL 解析
│   ├── wiki.py          # Wiki 操作（API 模式）
│   └── docx.py          # 文档 Block → Markdown 转换（API 模式）
├── .env.example         # API 模式凭证模板
├── requirements.txt
└── install.bat          # Windows 一键安装
```

## 常见问题

**Q: session 过期了怎么办？**

重新运行 `python fd.py login` 即可。

**Q: 浏览器模式和 API 模式有什么区别？**

浏览器模式用你的个人账号登录，无需创建应用，适合个人使用。API 模式通过飞书开放平台应用凭证访问，适合自动化场景。

**Q: 支持哪些文档类型？**

目前支持 docx（新版文档）和 doc（旧版文档）的内容读取。Sheet、Bitable 等类型仅能列出元信息。

## License

[MIT](LICENSE)
