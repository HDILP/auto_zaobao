"""发布：把海报图上传到图床，再发一条带图的文章。"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import requests

from .config import Settings
from .signing import SigningError, sign_note, sign_upload

UPLOAD_URL = "https://api.yaerxing.com/OSSUploadImage4.php"
NOTE_URL = "https://api.yaerxing.com/UploadNote2"

HEADERS = {
    "Connection": "Keep-Alive",
    "Charset": "UTF-8",
    "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 10; PJJ110 Build/SKQ1.221119.001)",
    "Host": "api.yaerxing.com",
    "Accept-Encoding": "gzip",
}


@dataclass
class PublishResult:
    """发布结果。"""

    ok: bool
    article_id: str = ""
    reason: str = ""


class Publisher:
    """发文客户端。"""

    def __init__(self, settings: Settings, session: Any | None = None) -> None:
        self.settings = settings
        self.session = session or requests

    def upload_image(self, file_path: str, *, attempts: int = 3) -> str:
        """上传单张图片，返回图片 URL；失败返回空串。"""

        import os

        for attempt in range(1, attempts + 1):
            payload = dict(self.settings.common)
            call_id = str(int(time.time() * 1000))
            payload.update(
                {
                    "dir_name": "stupnote",
                    "call_id": call_id,
                    "id": "0",
                    "url_name": "",
                    "group_id": "",
                    "device_token": "",
                }
            )
            try:
                payload["api_sig"] = sign_upload(
                    payload, self.settings.api_salt, self.settings.api_key_fragment
                )
            except SigningError as exc:
                print(f"❌ 签名失败：{exc}")
                return ""

            print(f"上传图片 {os.path.basename(file_path)}（第 {attempt} 次）")
            try:
                with open(file_path, "rb") as fh:
                    response = self.session.post(
                        UPLOAD_URL,
                        headers=HEADERS,
                        data=payload,
                        files={"file": (os.path.basename(file_path), fh, "image/png")},
                        timeout=60,
                    )
            except Exception as exc:  # noqa: BLE001 - 网络异常统一重试
                print(f"  上传异常：{exc}")
                time.sleep(3)
                continue

            if response.status_code != 200:
                print(f"  HTTP {response.status_code}")
                time.sleep(3)
                continue

            try:
                body = response.json()
            except ValueError:
                print("  响应不是 JSON")
                time.sleep(3)
                continue

            if body.get("res") == 2:
                print(f"  接口报错（res=2）：{body.get('error')}")
                return ""

            url = body.get("url", "")
            if url:
                print(f"  上传成功：{url}")
                return str(url)

            print(f"  响应里没有 url：{body}")
            time.sleep(3)

        return ""

    def publish_article(
        self,
        image_urls: list[str],
        news_date: str,
        *,
        head_title: str = "",
        title: str | None = None,
        content: str | None = None,
    ) -> PublishResult:
        """发一条带图的文章。"""

        if not image_urls:
            return PublishResult(False, reason="没有图片 URL，跳过发布")

        payload = dict(self.settings.common)
        call_id = str(int(time.time() * 1000))
        payload.update(
            {
                "title": title or f"每日早报 {news_date}",
                "content": content or _default_content(head_title),
                "urls": "[" + ",".join(f'"{u}"' for u in image_urls) + "]",
                "urls2": "",
                "attachment_urls": "",
                "call_id": call_id,
                "id": "0",
                "group_id": "",
                "device_token": "",
            }
        )

        try:
            payload["api_sig"] = sign_note(payload, self.settings.api_salt, self.settings.api_key_fragment)
        except SigningError as exc:
            return PublishResult(False, reason=f"签名失败：{exc}")

        print(f"发布文章：{payload['title']}（{len(image_urls)} 张图）")
        try:
            response = self.session.post(NOTE_URL, data=payload, headers=HEADERS, timeout=60)
        except Exception as exc:  # noqa: BLE001
            return PublishResult(False, reason=f"发布异常：{exc}")

        if response.status_code != 200:
            return PublishResult(False, reason=f"HTTP {response.status_code}")

        try:
            body = response.json()
        except ValueError:
            return PublishResult(False, reason=f"响应不是 JSON：{response.text[:200]}")

        article_id = str(body.get("id", ""))
        if body.get("res") == 0 and article_id:
            print(f"✅ 发布成功，文章 id = {article_id}")
            return PublishResult(True, article_id=article_id)

        return PublishResult(False, reason=f"平台返回：{body}")


def _default_content(head_title: str = "") -> str:
    tail = "今天是新的一天，来看看发生了什么大事吧！#早报 #新闻"
    if head_title:
        return f"{head_title}。{tail}"
    return tail
