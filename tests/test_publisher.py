"""发文逻辑：用假响应覆盖成功、失败与签名错误。"""

import json

from zaobao.config import load_settings
from zaobao.publisher import Publisher, _default_content


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.text = json.dumps(payload, ensure_ascii=False)

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, upload=None, note=None, status_code=200):
        self.upload = upload
        self.note = note
        self.status_code = status_code
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if "OSSUploadImage4" in url:
            payload = self.upload if self.upload is not None else {"res": 0, "url": "https://img/a.png"}
            return FakeResponse(payload, self.status_code)
        payload = self.note if self.note is not None else {"res": 0, "id": "12345"}
        return FakeResponse(payload, self.status_code)


def _settings(**overrides):
    env = {
        "CONFIG": json.dumps({"api_key": "K", "openid": "O"}),
        "API_SALT": "s",
        "API_KEY_FRAGMENT": "f",
    }
    return load_settings(env, **overrides)


def _png(tmp_path):
    path = tmp_path / "zaobao.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
    return path


def test_upload_image_returns_url(tmp_path):
    publisher = Publisher(_settings(), session=FakeSession())
    assert publisher.upload_image(str(_png(tmp_path))) == "https://img/a.png"


def test_upload_image_failure_returns_empty(tmp_path):
    publisher = Publisher(_settings(), session=FakeSession(upload={"res": 1, "error": "boom"}))
    assert publisher.upload_image(str(_png(tmp_path))) == ""


def test_publish_article_success():
    publisher = Publisher(_settings(), session=FakeSession())
    result = publisher.publish_article(["https://img/a.png"], "2026-12-12")
    assert result.ok is True
    assert result.article_id == "12345"


def test_publish_article_uses_news_date_in_title():
    session = FakeSession()
    publisher = Publisher(_settings(), session=session)
    publisher.publish_article(["https://img/a.png"], "2026-12-12")
    url, kwargs = session.calls[-1]
    assert kwargs["data"]["title"] == "每日早报 2026-12-12"


def test_publish_article_failure_reports_reason():
    publisher = Publisher(_settings(), session=FakeSession(note={"res": 3, "error": "nope"}))
    result = publisher.publish_article(["https://img/a.png"], "2026-12-12")
    assert result.ok is False
    assert result.reason


def test_publish_article_without_images_is_skipped():
    publisher = Publisher(_settings(), session=FakeSession())
    result = publisher.publish_article([], "2026-12-12")
    assert result.ok is False


def test_default_content_keeps_tags():
    assert "#早报 #新闻" in _default_content()
    assert _default_content("人间值得").startswith("人间值得")
