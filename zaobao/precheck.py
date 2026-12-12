"""发布预检：先确认接口里的早报还没发过，再决定要不要跑抓图。

定时档位一天会跑很多次，如果每一档都装字体、跑 Playwright，既慢又浪费 runner。
这里只做一次轻量 HTTP 探测（不碰 Playwright、不碰上传接口）：

    接口日期 == 已发布日期  ->  跳过（今天已经发过了）
    接口日期 <  已发布日期  ->  跳过（接口还没更新，不发过期内容）
    接口日期 >  已发布日期  ->  继续（值得抓图发布）
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable

from .config import DEFAULT_STATE_FILE, DEFAULT_TARGET_URL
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


def _request_once(url: str, timeout: float) -> dict:
    payload = json.dumps({"format": "json"}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"content-type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    if not isinstance(body, dict):
        raise PrecheckError("接口返回的不是对象")
    return body


def fetch_news_date(url: str, timeout: float = 30.0, attempts: int = 3) -> str:
    """调用接口取当天的早报日期；网络抖动时重试几次。"""
    last: Exception | None = None
    for attempt in range(1, max(1, attempts) + 1):
        try:
            body = _request_once(url, timeout)
            if body.get("code") != 200:
                raise PrecheckError("接口返回异常")
            data = body.get("data")
            if not isinstance(data, dict):
                raise PrecheckError("接口没有返回 data")
            return str(data.get("date") or "")
        except (urllib.error.URLError, OSError, ValueError, PrecheckError) as exc:
            last = exc
            if attempt < max(1, attempts):
                time.sleep(3 * attempt)
    raise PrecheckError(f"接口请求失败：{last}")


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


def main(argv: list[str] | None = None) -> int:
    """独立入口：python -m zaobao.precheck

    只用标准库，可以在还没装依赖的 runner 上直接跑。
    """
    from .outputs import set_output

    argv = list(sys.argv[1:] if argv is None else argv)
    target_url = DEFAULT_TARGET_URL
    state_file = DEFAULT_STATE_FILE
    for index, arg in enumerate(argv):
        if arg == "--target-url" and index + 1 < len(argv):
            target_url = argv[index + 1]
        elif arg == "--state-file" and index + 1 < len(argv):
            state_file = argv[index + 1]
    target_url = os.environ.get("TARGET_URL") or target_url
    state_file = os.environ.get("STATE_FILE") or state_file

    try:
        should_run, news_date, reason = check(target_url, state_file)
    except PrecheckError as exc:
        print(f"❌ 预检失败：{exc}")
        set_output("should_run", "false")
        set_output("news_date", "")
        set_output("reason", str(exc))
        return 1
    print(("✅" if should_run else "⏭️") + f" 预检：{reason}")
    set_output("should_run", "true" if should_run else "false")
    set_output("news_date", news_date)
    set_output("reason", reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
