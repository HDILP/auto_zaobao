"""抓图：打开海报页，等就绪信号后整页截图。

海报页约定（见 HDILP/zaobao 的 public/poster.html）：
    window.__POSTER_READY__ === true   数据与字体都就绪
    window.__POSTER_META__             { date, newsCount, headTitle }
    window.__POSTER_ERROR__            抓取失败时的原因
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import struct
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Mobile Safari/537.36"
)
POSTER_WIDTH = 1080
POSTER_HEIGHT = 1440


class CaptureError(RuntimeError):
    """抓图失败。"""


@dataclass
class CaptureResult:
    """一次抓图的产物信息。"""

    path: str
    width: int
    height: int
    news_date: str
    news_count: int
    head_title: str
    sha256: str
    meta_path: str


def png_size(path: str | Path) -> tuple[int, int]:
    """读 PNG 头拿到尺寸（不依赖 Pillow）。"""

    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise CaptureError(f"{path} 不是 PNG 文件")
    return struct.unpack(">II", head[16:24])


async def capture_poster(
    target_url: str,
    out_path: str | Path,
    *,
    width: int = POSTER_WIDTH,
    height: int = POSTER_HEIGHT,
    scale: int = 2,
    timeout_ms: int = 45000,
    retries: int = 2,
) -> CaptureResult:
    """抓一张海报图并落盘，同时写出同名 .json 元信息。"""

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:  # pragma: no cover - 环境问题
        raise CaptureError(f"缺少 playwright：{exc}") from exc

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None

    for attempt in range(1, retries + 2):
        try:
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(headless=True)
                try:
                    context = await browser.new_context(
                        user_agent=DEFAULT_USER_AGENT,
                        viewport={"width": width, "height": height},
                        device_scale_factor=scale,
                        timezone_id="Asia/Shanghai",
                        locale="zh-CN",
                        is_mobile=True,
                        has_touch=True,
                    )
                    page = await context.new_page()
                    await page.goto(target_url, wait_until="domcontentloaded", timeout=timeout_ms)
                    await page.wait_for_function("window.__POSTER_READY__ === true", timeout=timeout_ms)

                    error = await page.evaluate("window.__POSTER_ERROR__ || null")
                    if error:
                        raise CaptureError(f"海报页报错：{error}")

                    meta = await page.evaluate("window.__POSTER_META__ || null")
                    if not meta:
                        raise CaptureError("海报页没有暴露 window.__POSTER_META__")

                    await page.screenshot(path=str(out), animations="disabled")
                finally:
                    await browser.close()

            got_w, got_h = png_size(out)
            if (got_w, got_h) != (width * scale, height * scale):
                raise CaptureError(f"截图尺寸不符：{got_w}x{got_h}，期望 {width * scale}x{height * scale}")

            sha = hashlib.sha256(out.read_bytes()).hexdigest()
            result = CaptureResult(
                path=str(out),
                width=got_w,
                height=got_h,
                news_date=str(meta.get("date", "")),
                news_count=int(meta.get("newsCount", 0) or 0),
                head_title=str(meta.get("headTitle", "") or ""),
                sha256=sha,
                meta_path=str(out.with_suffix(".json")),
            )
            Path(result.meta_path).write_text(
                json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return result
        except Exception as exc:  # noqa: BLE001 - 统一转成 CaptureError 后重试
            last_error = exc
            if attempt <= retries:
                await asyncio.sleep(3 * attempt)

    raise CaptureError(f"抓图失败：{last_error}")
