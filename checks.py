"""Checks: which of a kind's newest listings get pushed (the decision tree is in check() below)."""
import datetime as dt
import random
import time

import ai
import db
import prices
from state import log, now


def check(cfg, s, K, pool):
    """The decision tree for one kind's newest listings → [(rule, listing, tag)] to push (tag '❓' = not sure).

    1. rules on the search data      new listing (not alerted before) that matches a rule → HIT
                                      matches no rule but would if an unstated fact were favourable → NOT SURE
    2. full description              HIT: open the listing page; still matches (or only light damage) → keep,
                                      else skip (remembered, never asked again)
    3. AI (DeepSeek)                  every HIT and, within the day budget, NOT SURE listings: identifies the model,
                                      reads specs/damage from text + photos. Still matches → push;
                                      HIT the AI cannot confirm → push with ❓; NOT SURE that fails → dropped
    4. heavy-damage gate             badly broken → only if still in the top 30 % of deals (P ≥ 70)"""
    rules = K.cfg.get("rules", [])
    hits = [(ru, r) for r in pool if r["id"] not in s["alerted"] and (ru := K.first_rule(cfg, r))]
    hits.sort(key=lambda h: rules.index(h[0]))
    hits = verify_hits(cfg, s, hits, K)
    checked = s.setdefault("ai_checked", {})
    hit_ids = {x["id"] for _, x in hits}
    unsure = [(ru, r) for r in pool if r["id"] not in s["alerted"] and r["id"] not in checked
              and r["id"] not in hit_ids and not K.first_rule(cfg, r) and (ru := K.maybe_rule(cfg, r))]
    n_ai = ai_budget(cfg, s) - len(hits)
    unsure = verify_hits(cfg, s, unsure[:n_ai], K) if n_ai > 0 else []
    keep_u = []
    for ru, r in unsure:  # the full description already settles it ("24 inch"): no AI call needed
        if K.first_rule(cfg, r) or K.maybe_rule(cfg, r):
            keep_u.append((ru, r))
        else:
            checked[r["id"]] = {"at": now(), "ok": False, "ai": False}
    if cfg.get("lowball"):
        hits += lowball(cfg, s, pool, hit_ids | {x["id"] for _, x in keep_u}, K)
    return gate(cfg, s, ai_pass(cfg, s, hits, keep_u, K), K)


# ---------------------------------------------------------------- checks before a push
def heavy_gate(cfg, r, K):
    """Heavily damaged listings only notify when they are still an exceptional deal at 10 % of the fair value."""
    if K.severity(r) != "heavy":
        return True
    pc = prices.percentile(prices.REF, r, K, "heavy")
    return pc is None or pc >= cfg.get("heavy_min_percentile", 70)


def gate(cfg, s, hits, K):
    out = []
    for ru, r, tag in hits:
        if heavy_gate(cfg, r, K):
            out.append((ru, r, tag))
        else:
            s["alerted"][r["id"]] = {"at": now(), "skipped": "heavy damage, below heavy_min_percentile", "rule": ru["name"]}
            log(f"SKIP heavy P<{cfg.get('heavy_min_percentile', 70)} [{ru['name']}] {r['id']} {r.get('title')!r}")
            print(f"  SKIP heavy (P too low) [{ru['name']}] {r.get('title')!r}")
    return out


LOWBALL_MAX = 2.0  # look at "bieden vanaf" listings asking up to 2 × a rule's price limit
LOWBALL_EST = 1.5  # realistic price = min(1.5 × highest bid, or 1.5 × minimum bid if none, asking price)


def lowball(cfg, s, pool, hit_ids, K, limit=3):
    """Listings asking more than the rule allows but taking bids, whose realistic price still fits it:
    min(1.5 × highest bid (or minimum bid when nobody bid), asking price) strictly under the limit. E.g. €110 limit:
    "Vraagprijs €175, bieden vanaf €60" → ~€90 notifies; "bieden vanaf €100" → ~€150 does not. The minimum bid is only
    on the listing page, so at most `limit` new candidates per run are opened (a few seconds apart), each once."""
    def rule_of(r):
        return K.first_rule(cfg, r)
    done = s.setdefault("lowball_checked", {})
    cand = [r for r in pool if r.get("ptype") == "MIN_BID" and r.get("price") and r["id"] not in s["alerted"]
            and r["id"] not in done and r["id"] not in hit_ids and not rule_of(r)
            and rule_of(dict(r, price=r["price"] / LOWBALL_MAX))]
    out = []
    for i, r in enumerate(cand[:limit]):
        time.sleep(random.uniform(3, 5))
        done[r["id"]] = now()
        try:
            d = db.fetch_details(r["url"])
        except Exception as e:  # noqa: BLE001
            if "404" in str(e) or "410" in str(e):
                continue
            print(f"  lowball check stopped: {str(e)[:80]}")  # 403/429/timeouts: no more page loads this run
            break
        mb = d.get("min_bid")
        if not mb or mb >= r["price"]:
            continue
        # what it will realistically sell for: 1.5 × the highest bid (or the minimum bid if nobody bid), at most the ask
        est = min(LOWBALL_EST * (d.get("top_bid") or mb), r["price"])
        r2 = dict(r, desc=d["desc"] or r.get("desc"), n_bids=d["n_bids"], top_bid=d["top_bid"], views=d["views"],
                  imgs=r.get("imgs") or d.get("imgs"), ask=r["price"], min_bid=mb, price=est)
        r2 = K.parse(r2)
        ru = rule_of(r2)
        if ru and est < ru.get("max_price", float("inf")) * K.price_factor(cfg, r2):  # strictly under the limit
            out.append((ru, r2))
            print(f"  LOWBALL [{ru['name']}] pide €{r['price']:.0f}, puja mín €{mb:.0f}, estimado €{est:.0f}: {r['title'][:60]}")
        else:
            print(f"  lowball no: pide €{r['price']:.0f}, puja mín €{mb:.0f}, estimado €{est:.0f} · {r['title'][:50]}")
    for k in [k for k, v in done.items() if v < (dt.datetime.now() - dt.timedelta(days=30)).strftime("%Y-%m-%d")]:
        done.pop(k)
    return out


def verify_hits(cfg, s, hits, K):
    """Before notifying, read the full listing: the search API only returns the first ~250 characters of the
    description, and defects ("valt donkerder uit", "krassen") are often further down. A hit whose full text
    no longer passes its rules is marked as handled without a push. A failed fetch keeps the hit (better a push
    than a miss); a 404/410 means it is already gone."""
    out = []
    for i, (ru, r) in enumerate(hits):
        if i:
            time.sleep(random.uniform(2, 4))
        try:
            d = db.fetch_details(r["url"])
        except Exception as e:  # noqa: BLE001
            if "404" in str(e) or "410" in str(e):
                s["alerted"][r["id"]] = {"at": now(), "skipped": "gone"}
                continue
            out.append((ru, r))
            continue
        r = K.parse(dict(r, desc=d["desc"] or r.get("desc"), n_bids=d["n_bids"], top_bid=d["top_bid"],
                         views=d["views"], imgs=r.get("imgs") or d.get("imgs")))
        ru2 = K.first_rule(cfg, r)
        if ru2 or (cfg.get("damage", "warn") == "warn" and K.severity(r) != "heavy"):  # warn mode: keep it, the push shows the damage
            out.append((ru2 or ru, r))
        else:
            s["alerted"][r["id"]] = {"at": now(), "skipped": "full description fails the rules", "rule": ru["name"]}
            log(f"SKIP [{ru['name']}] {r['id']} {r.get('title')!r}: full description fails ({r.get('damage')})")
            print(f"  SKIP [{ru['name']}] {r.get('title')!r}: {r.get('damage')} · {r['url']}")
    return out


# ---------------------------------------------------------------- AI second opinion (ai.py, DeepSeek)
def ai_budget(cfg, s, hits=0):
    """How many listings the AI may check this run: every hit (they are about to be pushed, so they always get
    checked while the day budget lasts) and 'not sure' listings up to max_per_run in total."""
    a = cfg.get("ai") or {}
    if not a.get("enabled", True) or not ai.key():
        return 0
    day = dt.date.today().isoformat()
    d = s.setdefault("ai_day", {})
    if d.get("date") != day:
        d.clear()
        d.update(date=day, n=0)
    return max(0, min(max(a.get("max_per_run", 6), hits), a.get("max_per_day", 150) - d["n"]))


def ai_pass(cfg, s, hits, unsure, K):
    """Ask the AI about every hit and every 'not sure' listing (hits first, within the budget). Returns the list of
    (rule, listing, tag) to notify: tag '' = rule confirmed, '❓' = still not sure (notified anyway, the user prefers
    one push too many over a miss). 'Not sure' listings that the AI shows do not fit are dropped quietly."""
    todo = [("hit", ru, r) for ru, r in hits] + [("unsure", ru, r) for ru, r in unsure]
    n = ai_budget(cfg, s, len(hits))
    asked = todo[:n]
    answers = []
    if asked:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=4) as ex:
            answers = list(ex.map(lambda x: ai.ask(x[2], K), asked))
        s["ai_day"]["n"] += len(asked)
        s.setdefault("today", {})["ai"] = s.get("today", {}).get("ai", 0) + len(asked)
    out = []
    for i, (what, ru, r) in enumerate(todo):
        a = answers[i] if i < len(answers) else None
        if what == "unsure" and i >= len(asked):
            continue  # over budget: stays unchecked, retried next run
        r2 = ai.apply(r, a, K)
        if a:
            u = a.get("usage") or {}
            print(f"  AI {r['id']} {what}: {a.get('model')} {a.get('res')} new €{a.get('new_price_eur')} "
                  f"({a.get('confidence')}) · tokens in {u.get('prompt_tokens')} out {u.get('completion_tokens')}")
        ru2 = K.first_rule(cfg, r2)
        if what == "hit":
            if not ru2 and K.severity(r2) == "heavy":  # the AI found heavy damage: must cost ≤ 50 % of the limit
                s["alerted"][r["id"]] = {"at": now(), "skipped": "heavy damage over the 50 % limit", "rule": ru["name"]}
                log(f"SKIP heavy [{ru['name']}] {r['id']} {r.get('title')!r}: {(a or {}).get('defects')}")
                continue
            out.append((ru2 or ru, r2, "" if ru2 or not a else "❓"))
            continue
        s.setdefault("ai_checked", {})[r["id"]] = {"at": now(), "ok": bool(ru2), "ai": bool(a)}
        if ru2:
            out.append((ru2, r2, ""))
        elif not a or K.maybe_rule(cfg, r2):  # AI failed or still could not tell
            out.append((ru, r2, "❓"))
        else:
            log(f"AI-NO [{ru['name']}] {r['id']} {r.get('title')!r}: {a.get('model')} {a.get('res')} {a.get('inch')}\"")
    return out
