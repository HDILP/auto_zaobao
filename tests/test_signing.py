"""签名回归测试：固定向量必须与线上历史行为一致。

向量用测试盐值（test-salt / test-fragment）生成，锁的是**算法**而不是密钥：
真实盐值与密钥片段只存在于 GitHub Secrets，不进代码库。
生成方式与重构前 send_coin.py / publish_zaobao.py 的逻辑逐字节一致
（重构时已用真实密钥做过一次新旧实现比对，全部相同）。
"""

import pytest

from zaobao.signing import SigningError, sign_note, sign_upload

SALT = "test-salt"
FRAGMENT = "test-fragment"

UPLOAD_PAYLOAD = {
    "api_key": "TEST_API_KEY",
    "openid": "TEST_OPENID",
    "call_id": "1736180591000",
    "dir_name": "stupnote",
    "id": "0",
    "url_name": "",
    "group_id": "",
    "device_token": "",
}

NOTE_PAYLOAD = {
    "api_key": "TEST_API_KEY",
    "openid": "TEST_OPENID",
    "call_id": "1736180591000",
    "title": "每日早报 2025-01-06",
    "content": "正文",
    "urls": '["https://example.com/a.png"]',
    "urls2": "",
    "attachment_urls": "",
    "id": "0",
    "group_id": "",
    "device_token": "",
}


def test_sign_upload_matches_legacy_vector():
    assert sign_upload(UPLOAD_PAYLOAD, SALT, FRAGMENT) == "414C359E8691A05363348AC35545A9C4"


def test_sign_note_matches_legacy_vector():
    assert sign_note(NOTE_PAYLOAD, SALT, FRAGMENT) == "6572297FBB6B7EFFA1004E708147501C"


def test_sign_upload_ignores_api_sig_field():
    payload = dict(UPLOAD_PAYLOAD, api_sig="OLD")
    assert sign_upload(payload, SALT, FRAGMENT) == sign_upload(UPLOAD_PAYLOAD, SALT, FRAGMENT)


def test_sign_note_only_uses_three_keys():
    payload = dict(NOTE_PAYLOAD, extra="ignored")
    assert sign_note(payload, SALT, FRAGMENT) == sign_note(NOTE_PAYLOAD, SALT, FRAGMENT)


def test_signature_depends_on_call_id_tail():
    a = sign_upload(dict(UPLOAD_PAYLOAD, call_id="1736180591000"), SALT, FRAGMENT)
    b = sign_upload(dict(UPLOAD_PAYLOAD, call_id="1736180591999"), SALT, FRAGMENT)
    assert a != b


def test_missing_call_id_raises():
    with pytest.raises(SigningError):
        sign_upload({"api_key": "x"}, SALT, FRAGMENT)
    with pytest.raises(SigningError):
        sign_note({"api_key": "x"}, SALT, FRAGMENT)
