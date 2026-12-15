# -*- coding: utf-8 -*-
"""咪哩约课 琪琪 课程预约监控（云版本，GitHub Actions 用）。

- 每 5 分钟由 GitHub Actions 调用一次。
- 有人预约或取消预约（预约人数或名单变化）时，通过 Server酱 / PushPlus 推送到公众号。
- 开课前 100 分钟窗口内有人成功约课（含窗口内新增预约）时，通过 Bark 推送到 iPhone 响铃。
- 状态保存在 mili_state.json，由 workflow 提交回仓库，避免重复提醒。
- 环境变量 BARK_KEY（Bark 推送 key，或完整 BARK_URL）、SERVERCHAN_KEY、PUSHPLUS_TOKEN。
- TEST_PUSH=1 时只发测试消息。
"""
import gzip
import hashlib
import json
import os
import sys
import time
import traceback
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timedelta, timezone

API_KEY = "Mp6AbNLllvJRp7tB"
BASE = "https://api-esa.miliyoga.com/fronts/"
APP_VERSION = "217"
PLATFORM = "WX_XCX"

STORES = [
    ("pck2lzh0db", "麓湖店"),
    ("1metnl4z6d", "大悦城店"),
]
COACH_ID = 117772
COACH_NAME = "琪琪"
LEAD_MINUTES = 100
TZ = timezone(timedelta(hours=8))  # Asia/Shanghai
STATE_FILE = "mili_state.json"


class MiliClient:
    def __init__(self, pk, token="", appversion=APP_VERSION):
        self.pk = pk
        self.token = token
        self.appversion = appversion

    def _sign(self, items):
        pair = "&".join(f"{k}={items[k]}" for k in sorted(items))
        return hashlib.md5((API_KEY + pair + API_KEY).encode()).hexdigest()

    def request(self, method, path, params=None, accept_v="v1"):
        params = params or {}
        ts = int(time.time())
        hdr = {
            "X-Mili-Token": self.token,
            "X-Mili-Platform": PLATFORM,
            "X-Mili-Appversion": self.appversion,
            "X-Mili-Time": ts,
            "X-Mili-Preview": "",
            "X-Mili-Identity": 1,
        }
        sign_items = {}
        for k, v in params.items():
            sign_items[k] = v
        for k, v in hdr.items():
            if "X-Mili" in k:
                sign_items[k.lower()] = v
        hdr["X-Mili-Sign"] = self._sign(sign_items)
        hdr["content-type"] = "application/json" if method.upper() == "GET" else "application/x-www-form-urlencoded"
        hdr["Accept"] = f"application/vnd.api.{accept_v}+json"
        hdr["Accept-Encoding"] = "gzip, deflate"
        url = BASE + self.pk + path
        data = None
        if method.upper() == "GET":
            if params:
                url += "?" + urllib.parse.urlencode(params)
        else:
            data = urllib.parse.urlencode(params).encode()
        req = urllib.request.Request(url, data=data, headers=hdr, method=method.upper())
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            enc = r.headers.get("Content-Encoding", "")
            if enc == "gzip":
                raw = gzip.decompress(raw)
            elif enc == "deflate":
                raw = zlib.decompress(raw)
            return json.loads(raw.decode("utf-8"))


def log(msg):
    print(f"[{datetime.now(TZ).strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"classes": {}}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def send_bark(title, desp):
    key = (os.environ.get("BARK_KEY") or os.environ.get("BARK_URL") or "").strip()
    if not key:
        return False
    base = key.rstrip("/")
    if not base.startswith("http"):
        base = "https://api.day.app/" + base
    params = urllib.parse.urlencode(
        {"group": "咪哩约课", "sound": "alarm", "call": "1"}
    )
    url = (
        f"{base}/{urllib.parse.quote(title, safe='')}/"
        f"{urllib.parse.quote(desp, safe='')}?{params}"
    )
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode("utf-8", "replace")
    log("bark resp: " + body[:300])
    try:
        j = json.loads(body)
    except Exception:
        j = {}
    if j.get("code") == 200:
        return True
    raise RuntimeError("Bark failed: " + body[:200])


def send_push(title, desp):
    tried = []
    errors = []
    if os.environ.get("BARK_KEY") or os.environ.get("BARK_URL"):
        try:
            send_bark(title, desp)
            tried.append("bark")
        except Exception as e:
            errors.append(f"bark: {type(e).__name__} {e}")
    if os.environ.get("SERVERCHAN_KEY") or os.environ.get("PUSHPLUS_TOKEN"):
        try:
            send_wechat(title, desp)
            tried.append("wechat")
        except Exception as e:
            errors.append(f"wechat: {type(e).__name__} {e}")
    if errors:
        log("部分推送通道失败: " + "; ".join(errors))
    if tried:
        return
    if errors:
        raise RuntimeError("推送失败: " + "; ".join(errors))
    raise RuntimeError("未配置任何推送通道（BARK_KEY / SERVERCHAN_KEY / PUSHPLUS_TOKEN）")


def send_wechat(title, desp):
    key = os.environ.get("SERVERCHAN_KEY")
    if key:
        data = urllib.parse.urlencode({"title": title, "desp": desp}).encode()
        req = urllib.request.Request(
            f"https://sctapi.ftqq.com/{key}.send",
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
        log("serverchan resp: " + body[:300])
        try:
            j = json.loads(body)
        except Exception:
            j = {}
        if j.get("code") == 0 or j.get("errno") == 0:
            return True
        raise RuntimeError("ServerChan failed: " + body[:200])
    token = os.environ.get("PUSHPLUS_TOKEN")
    if token:
        payload = json.dumps(
            {"token": token, "title": title, "content": desp, "template": "markdown"}
        ).encode()
        req = urllib.request.Request(
            "https://www.pushplus.plus/send",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
        log("pushplus resp: " + body[:300])
        try:
            j = json.loads(body)
        except Exception:
            j = {}
        if j.get("code") == 200:
            return True
        raise RuntimeError("PushPlus failed: " + body[:200])
    raise RuntimeError("未配置 SERVERCHAN_KEY 或 PUSHPLUS_TOKEN")


def _name(u):
    if not isinstance(u, dict):
        return str(u)
    return u.get("nickname") or u.get("true_name") or u.get("name") or "?"


def fetch_classes():
    result = []
    for pk, store in STORES:
        client = MiliClient(pk)
        sche = client.request(
            "GET", f"/coachs/{COACH_ID}/schelist", {"ctype": 1, "include": "course"}
        )
        plans = sche.get("data") or []
        by_day = {}
        for p in plans:
            if str(p.get("coach_id")) != str(COACH_ID):
                continue
            by_day.setdefault(p.get("sdate_day"), set()).add(p.get("plan_id"))
        for day, plan_ids in by_day.items():
            try:
                groups = client.request(
                    "GET",
                    "/schedule/groups",
                    {"ctype": 1, "sdate": day, "include": "course,coach,users"},
                )
            except Exception as e:
                log(f"{store} {day} 查询失败: {type(e).__name__} {e}")
                continue
            for it in groups.get("data") or []:
                if str(it.get("coach_id")) != str(COACH_ID):
                    continue
                if it.get("plan_id") not in plan_ids:
                    continue
                users = it.get("users") if isinstance(it.get("users"), list) else []
                result.append(
                    {
                        "plan_id": it.get("plan_id"),
                        "store": store,
                        "date": it.get("sdate_day"),
                        "start": it.get("sdate_start"),
                        "end": it.get("sdate_end"),
                        "course": (it.get("course") or {}).get("course_name") or "",
                        "reserve": it.get("reserve_num") or it.get("reser_num") or 0,
                        "status_text": it.get("status_text") or "",
                        "users": [_name(u) for u in users],
                    }
                )
    return result


def start_dt(cls):
    return datetime.strptime(f"{cls['date']} {cls['start']}", "%Y-%m-%d %H:%M").replace(tzinfo=TZ)


def format_alert(cls, now):
    dt = start_dt(cls)
    wd = "一二三四五六日"[dt.weekday()]
    names = "、".join(cls["users"]) if cls["users"] else "（未显示名单）"
    left = int((dt - now).total_seconds() // 60)
    return (
        f"【咪哩约课提醒】{COACH_NAME}的课有人预约啦！\n\n"
        f"- 时间：{dt.month}月{dt.day}日（周{wd}）{cls['start']}-{cls['end']}\n"
        f"- 门店：{cls['store']}\n"
        f"- 课程：{cls['course']}\n"
        f"- 已预约：{cls['reserve']} 人：{names}\n"
        f"- 离开课还有约 {left} 分钟"
    )


def format_change(cls, prev_reserve, kind, now):
    dt = start_dt(cls)
    wd = "一二三四五六日"[dt.weekday()]
    names = "、".join(cls["users"]) if cls["users"] else "（未显示名单）"
    action = {
        "预约": "有人预约啦",
        "取消": "有人取消预约啦",
        "名单变更": "预约名单有变更",
    }.get(kind, "有变更")
    return (
        f"【咪哩约课提醒】{COACH_NAME}的课{action}！\n\n"
        f"- 时间：{dt.month}月{dt.day}日（周{wd}）{cls['start']}-{cls['end']}\n"
        f"- 门店：{cls['store']}\n"
        f"- 课程：{cls['course']}\n"
        f"- 预约人数：{prev_reserve} → {cls['reserve']} 人\n"
        f"- 当前名单：{names}\n"
        f"- 开课时间：{dt.month}月{dt.day}日（周{wd}）{cls['start']}"
    )


def check_once():
    state = load_state()
    classes = state.setdefault("classes", {})
    now = datetime.now(TZ)
    change_alerts = []
    ring_alerts = []
    seen = set()
    try:
        fetched = fetch_classes()
    except Exception as e:
        log(f"抓取失败: {type(e).__name__} {e}")
        traceback.print_exc()
        save_state(state)
        return 0
    for cls in fetched:
        pid = str(cls["plan_id"])
        seen.add(pid)
        users_hash = hashlib.sha256(
            "|".join(sorted(cls["users"])).encode()
        ).hexdigest()[:16]
        is_new = pid not in classes
        rec = classes.setdefault(pid, {})
        prev_reserve = rec.get("reserve")
        prev_hash = rec.get("users_hash")
        # 兼容旧状态文件：旧版只有 notified_sig，用于记录 100 分钟提醒
        if "notified_sig" in rec and "ringed_sig" not in rec:
            rec["ringed_sig"] = rec.get("notified_sig")
        if is_new:
            rec["notified_reserve"] = cls["reserve"]
            rec["notified_users_hash"] = users_hash
        elif "notified_reserve" not in rec:
            rec["notified_reserve"] = prev_reserve if prev_reserve is not None else cls["reserve"]
            rec["notified_users_hash"] = prev_hash if prev_hash is not None else users_hash
        rec.update(
            {
                "store": cls["store"],
                "date": cls["date"],
                "start": cls["start"],
                "end": cls["end"],
                "course": cls["course"],
                "reserve": cls["reserve"],
                "users_hash": users_hash,
                "status_text": cls["status_text"],
            }
        )
        try:
            dt = start_dt(cls)
        except Exception:
            continue
        reserve = cls["reserve"] or 0
        future = now < dt
        if not future:
            continue
        # 预约/取消变化 → 公众号消息
        if not is_new and rec.get("notified_reserve") is not None:
            base_reserve = rec.get("notified_reserve")
            base_hash = rec.get("notified_users_hash")
            if reserve != base_reserve or users_hash != base_hash:
                if reserve > base_reserve:
                    kind = "预约"
                elif reserve < base_reserve:
                    kind = "取消"
                else:
                    kind = "名单变更"
                change_alerts.append((cls, base_reserve, kind, users_hash))
        # 开课前 100 分钟内有人成功约课 → Bark 响铃
        if reserve > 0:
            notify_at = dt - timedelta(minutes=LEAD_MINUTES)
            if now >= notify_at:
                sig = f"{reserve}|{users_hash}"
                booked_now = (
                    not is_new
                    and prev_reserve is not None
                    and reserve > prev_reserve
                )
                if booked_now:
                    rec["pending_ring"] = True
                if rec.get("ringed_sig") is None or rec.get("pending_ring"):
                    ring_alerts.append((cls, sig))
    # 预约/取消 → 公众号消息（Server酱/ PushPlus）
    for cls, prev_reserve, kind, sig in change_alerts:
        pid = str(cls["plan_id"])
        rec = classes[pid]
        msg = format_change(cls, prev_reserve, kind, now)
        if kind == "预约":
            title = f"咪哩约课提醒：{COACH_NAME}的课有人预约"
        elif kind == "取消":
            title = f"咪哩约课提醒：{COACH_NAME}的课有人取消预约"
        else:
            title = f"咪哩约课提醒：{COACH_NAME}的课预约名单有变更"
        try:
            send_wechat(title, msg)
        except Exception as e:
            log(f"公众号推送异常 plan={pid}: {type(e).__name__} {e}")
            continue
        rec["notified_reserve"] = cls["reserve"]
        rec["notified_users_hash"] = sig
        log(
            f"已推送公众号变更 plan={pid} {cls['store']} {cls['date']} {cls['start']} "
            f"reserve={prev_reserve}->{cls['reserve']} {kind}"
        )
    # 开课前 100 分钟响铃 → Bark
    for cls, sig in ring_alerts:
        pid = str(cls["plan_id"])
        rec = classes[pid]
        msg = format_alert(cls, now)
        try:
            send_bark(f"咪哩约课提醒：{COACH_NAME}的课有人预约", msg)
        except Exception as e:
            log(f"Bark响铃异常 plan={pid}: {type(e).__name__} {e}")
            continue
        rec["ringed_sig"] = sig
        rec["notified_sig"] = sig
        rec["pending_ring"] = False
        rec["notified_at"] = now.isoformat()
        log(
            f"已响铃 plan={pid} {cls['store']} {cls['date']} {cls['start']} "
            f"reserve={cls['reserve']}"
        )
    for pid in list(classes.keys()):
        if pid not in seen:
            r = classes[pid]
            try:
                if now > start_dt(r) + timedelta(hours=3):
                    del classes[pid]
            except Exception:
                del classes[pid]
    state["last_heartbeat"] = now.strftime("%Y-%m-%d")
    save_state(state)
    return len(change_alerts) + len(ring_alerts)


def main():
    if os.environ.get("TEST_PUSH") or "--test" in sys.argv:
        send_push(
            "咪哩约课提醒测试",
            "这是一条测试消息：如果你看到它，说明推送已经打通。",
        )
        log("测试推送已发送")
        return
    n = check_once()
    log(f"本次检查完成，触发 {n} 条提醒")


if __name__ == "__main__":
    main()
