# 咪哩约课监控 · GitHub Actions 云版本

电脑关机也能自动查课，监控琪琪在**麓湖店**和**大悦城店**的课程：

- 有人**预约或取消预约**（预约人数/名单变化）→ 公众号消息（Server酱 / PushPlus）
- 开课前 100 分钟窗口内**有人成功约课**（含窗口内新预约）→ iPhone Bark 响铃

## 文件

- `mili_monitor_cloud.py`：监控脚本，直接调用咪哩接口，状态存 `mili_state.json`
- `.github/workflows/mili-monitor.yml`：**自续跑**工作流——一次运行内每 5 分钟检查一次，
  跑到约 5 小时结束前自动触发下一次运行，形成不间断的监控链；另有每 6 小时一次的 cron 兜底。

## 为什么不用普通 cron

GitHub 免费仓库的 `*/5` 定时任务会被严重节流，实测 48 小时内只跑了 9 次（间隔 3–11 小时），
开课前 100 分钟响铃根本来不及。所以改成「自己触发自己」：手动/兜底触发一次后，
每次运行结束前调用 GitHub API 启动下一次运行，实测是秒级生效，不受 cron 节流影响。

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
   - 选择 `mili-monitor` → Run workflow（勾选 test_push 可发测试消息）→ 运行一次。
   - 正式运行（不勾 test_push）会进入约 5 小时的轮询，结束时自动续跑下一次。
7. 之后无需人工干预，云端每 5 分钟检查一次，电脑关机也不影响。

## 注意

- 触发靠「自续跑 + 6 小时兜底 cron」，不依赖 GitHub 的 `*/5` 定时；如果发现监控停了（长时间没有 `chore: mili monitor state` 提交），在 Actions 页手动 Run workflow 即可重新拉起来。
- 状态文件 `mili_state.json` 会自动提交回仓库，避免同一变更/同一课程重复提醒。
- 如果 60 天仓库没有任何提交，GitHub 可能停用定时任务；脚本每天会更新 `mili_state.json` 里的 `last_heartbeat`，保持仓库活跃。
- 免费 Server酱额度有限（每天约 5 条）；配置 `PUSHPLUS_TOKEN` 后，Server酱失败（如额度用尽）会自动改用 PushPlus（免费版每天约 200 条）继续发公众号。响铃走 Bark，互不影响。
- 接口不返回预约人姓名（`users: false`），通知里只能写人数，名单一栏会显示「未显示名单」。
- 公众号提醒要明显：请在微信里关闭「方糖 Connect」的「消息免打扰」并置顶该服务号。

## 本地手动测试

```
set SERVERCHAN_KEY=你的key
set BARK_KEY=你的key
python mili_monitor_cloud.py --test
```
