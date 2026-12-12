"""命令行入口。

    python -m zaobao capture   # 只抓海报图
    python -m zaobao publish   # 用已抓到的图发布
    python -m zaobao run       # 抓图 + 发布
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .capture import CaptureError, capture_poster
from .config import DEFAULT_SCREENSHOT, DEFAULT_STATE_FILE, DEFAULT_TARGET_URL, ConfigError, load_settings
from .precheck import PrecheckError
from .precheck import check as run_precheck
from .publisher import Publisher
from .state import PublishState


def _local_tz():
    """东八区；部分 Windows 环境缺 tzdata，退回固定 +08:00。"""
    try:
        return ZoneInfo("Asia/Shanghai")
    except Exception:  # noqa: BLE001 - ZoneInfoNotFoundError 随平台变化
        return timezone(timedelta(hours=8))


TZ = _local_tz()


def set_output(name: str, value: str) -> None:
    """写 GitHub Actions 的 step output（本地运行时只打印）。"""

    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{name}={value}\n")
    print(f"[OUTPUT] {name}={value}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zaobao", description="每日早报自动发布")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--target-url", default=None, help=f"海报页地址（默认 {DEFAULT_TARGET_URL}）")
        p.add_argument("--state-file", default=None, help=f"状态文件（默认 {DEFAULT_STATE_FILE}）")
        p.add_argument("--screenshot", default=None, help=f"海报图输出（默认 {DEFAULT_SCREENSHOT}）")
        p.add_argument("--dry-run", action="store_true", help="只抓图，不上传不发布")

    add_common(sub.add_parser("capture", help="抓取海报图"))
    add_common(sub.add_parser("publish", help="发布文章"))
    add_common(sub.add_parser("run", help="抓图并发布"))
    add_common(sub.add_parser("precheck", help="只探测接口日期，判断今天是否还需要发布"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    # 预检不需要任何密钥，只做一次轻量接口探测
    if args.command == "precheck":
        return _precheck(args)

    try:
        settings = load_settings(
            target_url=args.target_url,
            state_file=args.state_file,
            screenshot=args.screenshot,
            allow_republish=None,
            dry_run=args.dry_run or None,
        )
    except ConfigError as exc:
        print(f"❌ 配置错误：{exc}")
        return 2

    # 告诉 workflow 这一轮是不是只抓图不发文
    set_output("dry_run", "true" if settings.dry_run else "false")

    if args.command in ("capture", "run"):
        try:
            result = asyncio.run(capture_poster(settings.target_url, settings.screenshot))
        except CaptureError as exc:
            print(f"❌ {exc}")
            set_output("ok", "false")
            set_output("news_date", "")
            return 1
        print(
            f"✅ 海报 {result.width}x{result.height}｜{result.news_date}｜{result.news_count} 条"
            f" → {result.path}"
        )
        set_output("ok", "true")
        set_output("news_date", result.news_date)
        set_output("screenshot", result.path)
        if args.command == "capture":
            return 0

    return _publish(settings)



def _precheck(args) -> int:
    """轻量预检：接口数据没更新或已经发过，就不必再跑抓图与发布。"""
    target_url = args.target_url or os.environ.get("TARGET_URL") or DEFAULT_TARGET_URL
    state_file = args.state_file or os.environ.get("STATE_FILE") or DEFAULT_STATE_FILE
    try:
        should_run, news_date, reason = run_precheck(target_url, state_file)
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


def _publish(settings) -> int:
    meta_path = Path(settings.screenshot).with_suffix(".json")
    if not meta_path.exists():
        print(f"❌ 缺少抓图元信息 {meta_path}，请先执行 capture")
        set_output("published", "false")
        return 1

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    news_date = str(meta.get("news_date") or "")
    state = PublishState.load(settings.state_file)

    if not settings.allow_republish and state.published_for(news_date):
        print(f"⏭️ {news_date} 已发布过（文章 {state.article_id or '?'}），本次跳过")
        set_output("published", "false")
        return 0

    if settings.dry_run:
        print("🧪 dry-run：抓到图但不发布")
        set_output("published", "false")
        return 0

    publisher = Publisher(settings)
    image_url = publisher.upload_image(settings.screenshot)
    if not image_url:
        print("❌ 图片上传失败，终止发布")
        set_output("published", "false")
        return 1

    result = publisher.publish_article([image_url], news_date, head_title=str(meta.get("head_title") or ""))
    if not result.ok:
        print(f"❌ {result.reason}")
        set_output("published", "false")
        return 1

    today = datetime.now(TZ).date().isoformat()
    PublishState(
        date=today,
        news_date=news_date or today,
        article_id=result.article_id,
        images=1,
        poster_sha=str(meta.get("sha256") or ""),
        published_at=datetime.now(TZ).isoformat(timespec="seconds"),
    ).save(settings.state_file)

    set_output("published", "true")
    set_output("article_id", result.article_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
