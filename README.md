# 咪哩约课监控 · GitHub Actions 云版本

电脑关机也能每分钟自动查课，有人预约琪琪的课且进入「开课前100分钟」时，通过 Server酱 推送到微信。

## 文件

- `mili_monitor_cloud.py`：监控脚本，直接调用咪哩接口，状态存 `mili_state.json`
- `.github/workflows/mili-monitor.yml`：每 5 分钟运行一次，并自动提交状态

## 部署步骤

1. 在 GitHub 新建一个 **Public** 仓库（公开仓库才能免费不限时跑 Actions），例如 `mili-monitor`。
2. 把本目录的 `mili_monitor_cloud.py` 传到仓库根目录：
   - 仓库页 → Add file → Create new file → 文件名填 `mili_monitor_cloud.py` → 粘贴内容 → Commit。
3. 新建 `.github/workflows/mili-monitor.yml`：
   - Add file → Create new file → 文件名填 `.github/workflows/mili-monitor.yml` → 粘贴内容 → Commit。
4. 获取 Server酱 SendKey：
   - 打开 https://sct.ftqq.com ，用微信扫码登录并关注「方糖」公众号。
   - 复制页面上你的 SendKey。
5. 在 GitHub 仓库设置 Secret：
   - Settings → Secrets and variables → Actions → New repository secret。
   - Name 填 `SERVERCHAN_KEY`，Value 粘贴 SendKey。
6. 开启 Actions 并测试：
   - 仓库顶部 Actions → 若提示启用，点启用。
   - 选择 `mili-monitor` → Run workflow → 运行一次。
   - 手动的 Run workflow 会发送一条测试消息（TEST_PUSH=1）；看到微信收到「咪哩约课提醒测试」即成功。
7. 之后每 5 分钟自动运行，无需电脑开机，也不需要翻墙。

## 注意

- GitHub Actions 的 cron 最小间隔 5 分钟，且高峰时可能延迟几分钟；开课前 100 分钟提醒的语义不受影响。
- 状态文件 `mili_state.json` 会自动提交回仓库，避免同一门课重复提醒。
- 如果 60 天仓库没有任何提交，GitHub 可能停用定时任务；脚本每天会更新 `mili_state.json` 里的 `last_heartbeat`，保持仓库活跃。
- 免费 Server酱额度有限（每天约 5 条）；如果提醒次数较多，可在 Secrets 里加 `PUSHPLUS_TOKEN` 并优先使用（当前脚本优先使用 SERVERCHAN_KEY，改优先级即可）。

## 本地手动测试

```
set SERVERCHAN_KEY=你的key
python mili_monitor_cloud.py --test
```
