"""请求签名。

⚠️ 算法与线上保持一致，改动会让发文接口直接拒绝请求。两个容易踩的细节：

1. 图片上传签名：把所有参数（除 api_sig）按 key 排序拼接，再加盐值与 call_id 派生串。
2. 文章签名：只拼接 api_key / call_id / openid 三个参数（不是全部参数），
   这与线上历史行为一致，不要"顺手修正"。

盐值与密钥片段都放在环境变量里，不进代码库。
"""

from __future__ import annotations

import hashlib

NOTE_SIG_KEYS = ("api_key", "call_id", "openid")


class SigningError(RuntimeError):
    """签名无法生成。"""


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def _tail_hash(call_id: str, fragment: str) -> str:
    """call_id 末四位 + 密钥片段 → 取 md5 的中间 16 位。"""
    if not call_id:
        raise SigningError("payload 缺少 call_id")
    return _md5(f"f0{str(call_id)[-4:]}{fragment}")[5:21]


def sign_upload(payload: dict, salt: str, fragment: str) -> str:
    """图片上传接口（OSSUploadImage4.php）的签名。"""

    result = "".join(f"{k}{v}" for k, v in sorted(payload.items()) if k != "api_sig")
    result += salt
    result += _tail_hash(str(payload.get("call_id", "")), fragment)
    return _md5(result).upper()


def sign_note(payload: dict, salt: str, fragment: str) -> str:
    """文章发布接口（UploadNote2）的签名。

    注意：与图片签名不同，这里只拼 api_key / call_id / openid 三个参数。
    """

    result = "".join(f"{k}{payload[k]}" for k in NOTE_SIG_KEYS if k in payload)
    result += salt
    result += _tail_hash(str(payload.get("call_id", "")), fragment)
    return _md5(result).upper()
