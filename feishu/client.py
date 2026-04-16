"""飞书 API 客户端"""

import lark_oapi as lark
from .config import get_app_id, get_app_secret, get_domain

_client: lark.Client | None = None


def get_client() -> lark.Client:
    """获取单例飞书客户端（tenant_access_token 自动管理）"""
    global _client
    if _client is None:
        domain = get_domain()
        if "larksuite" in domain:
            lark_domain = lark.LARK_DOMAIN
        else:
            lark_domain = lark.FEISHU_DOMAIN

        _client = (
            lark.Client.builder()
            .app_id(get_app_id())
            .app_secret(get_app_secret())
            .domain(lark_domain)
            .build()
        )
    return _client
