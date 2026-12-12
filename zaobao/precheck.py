"""发布预检：先确认接口里的早报还没发过，再决定要不要跑抓图。

定时档位一天会跑很多次，如果每一档都装字体、跑 Playwright，既慢又浪费 runner。
这里只做一次轻量 HTTP 探测（不碰 Playwright、不碰上传接口）：

    接口日期 == 已发布日期  ->  跳过（今天已经发过了）
    接口日期 <  已发布日期  ->  跳过（接口还没更新，不发过期内容）
    接口日期 >  已发布日期  ->  继续（值得抓图发布）
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable

from .state import PublishState


class PrecheckError(RuntimeError):
    """预检失败：接口不可用、返回结构不对、或没有日期。"""


def api_endpoint(target_url: str) -> str:
    """从海报页地址推出同源的接口地址（带 fresh=1 跳过缓存）。"""
    parsed = urllib.parse.urlsplit(target_url)
    if not parsed.scheme or not parsed.netloc:
        raise PrecheckError(f"海报页地址不合法：{target_url}")
    return urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, "/api/zaobao", "fresh=1", "")
    )


def fetch_news_date(url: str, timeout: float = 20.0) -> str:
    """调用接口取当天的早报日期。"""
    payload = json.dumps({"format": "json"}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise PrecheckError(f"接口请求失败：{exc}") from exc
    if not isinstance(body, dict) or body.get("code") != 200:
        raise PrecheckError("接口返回异常")
    data = body.get("data")
    if not isinstance(data, dict):
        raise PrecheckError("接口没有返回 data")
    return str(data.get("date") or "")


def decide(news_date: str, published: set[str]) -> tuple[bool, str]:
    """根据接口日期与已发布日期，决定这一档要不要真的跑发布。"""
    if not news_date:
        raise PrecheckError("接口没有返回早报日期")
    if not published:
        return True, f"首次发布 {news_date}"
    if news_date in published:
        return False, f"{news_date} 已经发布过，跳过"
    newest = max(published)
    if news_date < newest:
        return False, f"接口还是 {news_date}（比已发布的 {newest} 旧），跳过以免发过期内容"
    return True, f"{news_date} 比已发布的 {newest} 新，需要发布"


def check(
    target_url: str,
    state_file: str,
    fetcher: Callable[[str], str] | None = None,
) -> tuple[bool, str, str]:
    """返回 (是否该发布, 接口早报日期, 说明)。"""
    url = api_endpoint(target_url)
    news_date = (fetcher or fetch_news_date)(url)
    state = PublishState.load(state_file)
    published = {d for d in (state.news_date, state.date) if d}
    should_run, reason = decide(news_date, published)
    return should_run, news_date, reason
