# 每日早报自动发布

每天自动产出一张 3:4 的早报海报，上传后发到 App 的文章里。

```
上游 zaobao_v2（检测到日期变更 → repository_dispatch）
   │
   ▼
zaobao.yml ── capture ── Playwright 打开海报页 → 等就绪 → 截图 2160×2880
           └ publish ── 签名 → 上传图片 → 发文章 → 写 publish_state.json
   │
   ▼
watchdog.yml ── 当天全部失败时补发一次
```

## 模块

| 模块 | 职责 |
| --- | --- |
| `zaobao/config.py` | 从环境变量装配配置，缺项直接失败 |
| `zaobao/signing.py` | 请求签名（密钥在环境变量里，算法与线上一致） |
| `zaobao/capture.py` | Playwright 抓海报图，校验尺寸并落元信息 |
| `zaobao/publisher.py` | 上传图片 + 发文章 |
| `zaobao/state.py` | `publish_state.json` 读写与幂等判断 |
| `zaobao/cli.py` | `python -m zaobao capture|publish|run` |

## 环境变量与 Secrets

| 名称 | 说明 |
| --- | --- |
| `CONFIG` | App 公共参数 JSON（`api_key` / `openid` 等） |
| `API_SALT` | 签名盐值（🔒 曾在公开仓库里出现过，建议在上游平台轮换） |
| `API_KEY_FRAGMENT` | 签名密钥片段（🔒 同上） |
| `REPO_DISPATCH_PAT` | 看门狗 dispatch 用的 PAT |
| `TARGET_URL` | 海报页地址，默认 `https://zaobao.hdilp.top/poster.html` |
| `ALLOW_REPUBLISH` | `false` 时当天已发过就跳过 |
| `DRY_RUN` | `true` 时只抓图不发布 |

⚠️ 密钥不要写进代码、提交记录或日志。签名模块不会打印密钥原文。

## 触发方式

- `repository_dispatch`（事件名 `zaobao`）：上游 `zaobao_v2` 检测到日期变更时触发。
- `workflow_dispatch`：手动触发，可传 `allow_republish` / `target_url` / `dry_run`。
- 看门狗 `watchdog.yml`：北京时间 17:30 / 21:30 / 23:30 各查一次，当天全部失败才补发。

## 本地调试

```
pip install -r requirements-dev.txt
playwright install chromium

export CONFIG='{"api_key":"...","openid":"..."}'
export API_SALT='...'
export API_KEY_FRAGMENT='...'

python -m zaobao capture            # 只抓图，产物在 screenshots/
python -m zaobao run --dry-run      # 抓图但不发布
```

## 海报页约定

抓图依赖站点仓库 `HDILP/zaobao` 的 `public/poster.html`：

- 画布固定 1080×1440（3:4），不滚动。
- 数据与字体就绪后设置 `window.__POSTER_READY__ = true` 与
  `window.__POSTER_META__ = { date, newsCount, headTitle }`。
- 失败时设置 `window.__POSTER_ERROR__`。

## 排查

| 现象 | 原因 |
| --- | --- |
| 抓图超时 | 海报页没置 `__POSTER_READY__`：先在浏览器打开 `TARGET_URL` 看报错 |
| 抓图尺寸不符 | 海报页画布被改动，截图不再是 2160×2880 |
| 发布返回 res≠0 | 签名算法或 `CONFIG` 有问题，看 run 日志里平台返回的 error |
| 连续两天都跳过 | `publish_state.json` 里的 `news_date` 已是当天，属于幂等保护 |
