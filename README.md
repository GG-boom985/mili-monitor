# 咪哩约课监控 · GitHub Actions 云版本

电脑关机也能自动查课，监控琪琪在**麓湖店**和**大悦城店**的课程：

- 有人**预约或取消预约**（预约人数/名单变化）→ 公众号消息（Server酱 / PushPlus）
- 开课前 100 分钟窗口内**有人成功约课**（含窗口内新预约）→ iPhone Bark 响铃

## 文件

- `mili_monitor_cloud.py`：监控脚本，直接调用咪哩接口，状态存 `mili_state.json`
- `.github/workflows/mili-monitor.yml`：每 5 分钟运行一次，并自动提交状态

## 部署步骤

1. 在 GitHub 新建一个 **Public** 仓库（公开仓库才能免费不限时跑 Actions），例如 `mili-monitor`。
2. 把本目录的 `mili_monitor_cloud.py` 传到仓库根目录：
   - 仓库页 → Add file → Create new file → 文件名填 `mili_monitor_cloud.py` → 粘贴内容 → Commit。
3. 新建 `.github/workflows/mili-monitor.yml`：
   - Add file → Create new file → 文件名填 `.github/workflows/mili-monitor.yml` → 粘贴内容 → Commit。
4. 准备推送密钥：
   - **公众号**：打开 https://sct.ftqq.com ，微信扫码登录并关注「方糖」公众号，复制 SendKey。
   - **Bark 响铃**：在 iPhone Bark App 里复制推送地址，格式如 `https://api.day.app/你的key`。
5. 在 GitHub 仓库设置 Secret（Settings → Secrets and variables → Actions → New repository secret）：
   - `SERVERCHAN_KEY` = Server酱 SendKey
   - `BARK_KEY` = Bark key（或完整 Bark URL）
   - 可选：`PUSHPLUS_TOKEN` = PushPlus token
6. 开启 Actions 并测试：
   - 仓库顶部 Actions → 若提示启用，点启用。
   - 选择 `mili-monitor` → Run workflow（可勾选 test_push）→ 运行一次。
   - 手动运行会发测试消息；公众号收到「咪哩约课提醒测试」且 iPhone 响铃即成功。
7. 之后每 5 分钟自动运行，无需电脑开机，也不需要翻墙。

## 注意

- GitHub Actions 的 cron 最小间隔 5 分钟，且高峰时可能延迟几分钟；开课前 100 分钟响铃的语义不受影响。
- 状态文件 `mili_state.json` 会自动提交回仓库，避免同一变更/同一课程重复提醒。
- 如果 60 天仓库没有任何提交，GitHub 可能停用定时任务；脚本每天会更新 `mili_state.json` 里的 `last_heartbeat`，保持仓库活跃。
- 免费 Server酱额度有限（每天约 5 条）；预约/取消提醒走公众号，响铃走 Bark，两者互不影响。
- 公众号提醒要明显：请在微信里关闭「方糖 Connect」的「消息免打扰」并置顶该服务号。

## 本地手动测试

```
set SERVERCHAN_KEY=你的key
set BARK_KEY=你的key
python mili_monitor_cloud.py --test
```
