"""发布状态：publish_state.json 的读写与幂等判断。

看门狗（watchdog.yml）会读取同一个文件的 date 字段，所以文件名与字段名保持兼容。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class PublishState:
    """一次成功发布后的状态。"""

    date: str = ""          # 发布日（北京时间）
    news_date: str = ""     # 早报数据日期
    article_id: str = ""
    images: int = 0
    poster_sha: str = ""
    published_at: str = ""

    @classmethod
    def load(cls, path: str | Path) -> PublishState:
        p = Path(path)
        if not p.exists():
            return cls()
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        return cls(
            date=str(data.get("date", "")),
            news_date=str(data.get("news_date", "")),
            article_id=str(data.get("article_id", "")),
            images=int(data.get("images", 0) or 0),
            poster_sha=str(data.get("poster_sha", "")),
            published_at=str(data.get("published_at", "")),
        )

    def save(self, path: str | Path) -> None:
        p = Path(path)
        if p.parent != Path(""):
            p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def published_for(self, news_date: str) -> bool:
        """该早报日期是否已经发过。

        旧版状态文件没有 news_date 字段，用 date 兜底。
        """

        if not news_date:
            return False
        return news_date in {self.news_date, self.date}
