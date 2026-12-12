"""状态文件：读写、兼容旧文件、幂等判断。"""

import json

from zaobao.state import PublishState


def test_load_missing_file(tmp_path):
    state = PublishState.load(tmp_path / "nope.json")
    assert state.date == ""
    assert state.article_id == ""


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "publish_state.json"
    PublishState(
        date="2026-12-12",
        news_date="2026-12-12",
        article_id="5270181",
        images=1,
        poster_sha="abc",
        published_at="2026-12-12T00:23:06+08:00",
    ).save(path)

    loaded = PublishState.load(path)
    assert loaded.news_date == "2026-12-12"
    assert loaded.article_id == "5270181"
    assert loaded.poster_sha == "abc"


def test_legacy_file_without_news_date(tmp_path):
    path = tmp_path / "publish_state.json"
    path.write_text(json.dumps({"date": "2026-12-12", "article_id": "1", "images": 3}), encoding="utf-8")

    state = PublishState.load(path)
    assert state.news_date == ""
    assert state.published_for("2026-12-12") is True
    assert state.published_for("2026-12-13") is False


def test_published_for_uses_news_date():
    state = PublishState(date="2026-12-12", news_date="2026-12-12")
    assert state.published_for("2026-12-12") is True
    assert state.published_for("") is False
