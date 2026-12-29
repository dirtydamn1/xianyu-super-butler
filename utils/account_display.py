"""通知文案里的账号显示名。

推送消息里只写数字账号（如 1693406747）时，人眼很难分辨是哪个号。
统一用 :func:`account_display` 把账号显示成「数字（账户名）」，
账户名优先取闲鱼公开资料同步下来的昵称，没有则退到账号备注。
"""

from typing import Any


def format_account_display(cookie_id: Any, nickname: str = "", remark: str = "") -> str:
    """把账号 ID 格式化成「数字ID（账户名）」。

    昵称、备注都没有（或昵称就是数字本身）时只返回数字 ID，
    避免拼出「1693406747（）」这种空括号。
    """
    cid = str(cookie_id or "").strip()
    name = (nickname or "").strip() or (remark or "").strip()
    if not name or name == cid:
        return cid
    return f"{cid}（{name}）"


def account_display(cookie_id: Any) -> str:
    """查库取昵称/备注后格式化账号显示名；取不到就退回纯数字 ID。

    通知文案多处在日志/发送线程里调用，这里吞掉所有异常，不能因为查库失败
    把通知本身弄挂。
    """
    cid = str(cookie_id or "").strip()
    if not cid:
        return ""
    try:
        from app.db_manager import db_manager

        details = db_manager.get_cookie_details(cid) or {}
        return format_account_display(
            cid,
            details.get("nickname", ""),
            details.get("remark", ""),
        )
    except Exception:
        return cid
