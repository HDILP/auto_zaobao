"""每日早报自动发布。

模块划分：
    config     运行配置（全部来自环境变量）
    signing    请求签名（密钥来自环境变量，算法与线上一致）
    capture    用 Playwright 抓海报图
    publisher  上传图片 + 发文章
    state      发布状态读写与幂等判断
    cli        命令行入口
"""

__all__ = ["capture", "cli", "config", "publisher", "signing", "state"]
__version__ = "2.0.0"
