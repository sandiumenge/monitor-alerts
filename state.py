"""State between runs (data/alert_state.json, kept in the GitHub Actions cache): listings already alerted or
skipped, ids seen last run, AI budget of the day, pause after HTTP errors. Plus the alert log."""
import datetime as dt

import hunt

STATE_P = hunt.DATA / "alert_state.json"
LOG_P = hunt.DATA / "alerts.log"


def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def log(msg):
    with open(LOG_P, "a", encoding="utf-8") as f:
        f.write(f"{now()} {msg}\n")


def load_state():
    s = hunt.load(STATE_P, {"alerted": {}, "pause_until": None, "backoff_h": 1, "seeded": False})
    # before kinds/ the monitor counters had no prefix (TVs already used tv_…)
    if "seen_ids" in s:
        s.setdefault("monitor_seen_ids", s.pop("seen_ids"))
    d = s.get("today") or {}
    for a, b in (("new", "monitor_new"), ("alerts", "monitor_alerts")):
        if a in d:
            d.setdefault(b, d.pop(a))
    return s


def save_state(s):
    hunt.save(STATE_P, s)


def seed(s, cfg, pools):
    """pools: [(Kind, listings)]."""
    n = 0
    for K, rows in pools:
        for r in rows:
            ru = K.first_rule(cfg, r)
            if ru and r["id"] not in s["alerted"]:
                s["alerted"][r["id"]] = {"at": now(), "kind": K.name, "rule": ru["name"], "price": r.get("price"),
                                         "seeded": True}
                n += 1
    s["seeded"] = True
    return n

