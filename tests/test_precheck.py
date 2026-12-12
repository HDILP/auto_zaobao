"""发布预检：接口日期与已发布状态的比较逻辑。"""

import json

import pytest

from zaobao.precheck import PrecheckError, api_endpoint, check, decide


def test_api_endpoint_derives_fresh_api_url():
    url = api_endpoint("https://zaobao.hdilp.top/poster.html")
    assert url == "https://zaobao.hdilp.top/api/zaobao?fresh=1"


def test_api_endpoint_rejects_bad_url():
    with pytest.raises(PrecheckError):
        api_endpoint("not-a-url")


def test_decide_first_publish_runs():
    should_run, reason = decide("2026-12-13", set())
    assert should_run is True
    assert "2026-12-13" in reason


def test_decide_same_date_skips():
    should_run, reason = decide("2026-12-13", {"2026-12-13"})
    assert should_run is False
    assert "已经发布过" in reason


def test_decide_older_date_skips():
    should_run, reason = decide("2026-12-12", {"2026-12-13"})
    assert should_run is False
    assert "过期" in reason


def test_decide_newer_date_runs():
    should_run, reason = decide("2026-12-14", {"2026-12-13"})
    assert should_run is True
    assert "2026-12-14" in reason


def test_decide_without_date_raises():
    with pytest.raises(PrecheckError):
        decide("", {"2026-12-13"})


def test_check_uses_state_file(tmp_path):
    state = tmp_path / "publish_state.json"
    state.write_text(
        json.dumps({"date": "2026-12-12", "news_date": "2026-12-12"}), encoding="utf-8"
    )
    should_run, news_date, reason = check(
        "https://example.com/poster.html", str(state), fetcher=lambda _url: "2026-12-12"
    )
    assert should_run is False
    assert news_date == "2026-12-12"
    assert "已经发布过" in reason


def test_check_runs_when_state_is_newer(tmp_path):
    state = tmp_path / "publish_state.json"
    state.write_text(
        json.dumps({"date": "2026-12-12", "news_date": "2026-12-12"}), encoding="utf-8"
    )
    should_run, news_date, _reason = check(
        "https://example.com/poster.html", str(state), fetcher=lambda _url: "2026-12-13"
    )
    assert should_run is True
    assert news_date == "2026-12-13"


def test_check_handles_legacy_state_without_news_date(tmp_path):
    state = tmp_path / "publish_state.json"
    state.write_text(json.dumps({"date": "2026-12-12"}), encoding="utf-8")
    should_run, _news_date, _reason = check(
        "https://example.com/poster.html", str(state), fetcher=lambda _url: "2026-12-12"
    )
    assert should_run is False
