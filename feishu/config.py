"""飞书配置管理"""

import os
from pathlib import Path
from dotenv import load_dotenv

# 从项目根目录加载 .env
_env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_env_path)


def get_app_id() -> str:
    val = os.getenv("FEISHU_APP_ID", "")
    if not val:
        raise RuntimeError(
            "缺少 FEISHU_APP_ID，请在 .env 文件中配置。\n"
            "获取方式：https://open.larksuite.com/ → 创建应用 → 凭证与基础信息"
        )
    return val


def get_app_secret() -> str:
    val = os.getenv("FEISHU_APP_SECRET", "")
    if not val:
        raise RuntimeError(
            "缺少 FEISHU_APP_SECRET，请在 .env 文件中配置。\n"
            "获取方式：https://open.larksuite.com/ → 创建应用 → 凭证与基础信息"
        )
    return val


def get_domain() -> str:
    """返回飞书开放平台域名（国际版/国内版）"""
    return os.getenv("FEISHU_DOMAIN", "https://open.larksuite.com")
