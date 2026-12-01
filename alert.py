"""Marktplaats alerts. GitHub Actions runs `alert.py run --cloud` every 10 minutes; one run is:

  1. guard        night or paused after an HTTP error → stop
  2. fetch        per search (kinds/<name>.json): newest listings around each centre of its "area"
                  (Marktplaats search API, 3–6 s between requests; any HTTP error → pause 1 h, doubling up to 8 h)
  3. parse        per listing: type, brand, size, damage… only from what the listing says (kinds/<name>.py)
  4. reference    every listing seen grows the price reference behind the P score (prices.py)
  5. check        the decision tree per search (checks.py): rules → full description → AI → damage gate
  6. message      listing → push text (message.py); distance to the nearest point of "distance_from" (places.py)
  7. send         ntfy topic + Telegram channel of the search (notify.py); remembered so it never repeats
  8. save         state for the next run (state.py) + run summary on the GitHub page

Other commands:
  python -I alert.py test         rules of every search against stored listings (no network, no push)
  python -I alert.py ping         one TEST push per search (built by the real formatter)
  python -I alert.py example <kind>              post one real current listing, marked EXAMPLE
  python -I alert.py post <kind> <id> [<id> …]   post these listings to the search's Telegram channel
  python -I alert.py tg-chats     Telegram channels the bot was added to
  python -I alert.py seed | log | toast
"""
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hunt  # noqa: E402
import kinds  # noqa: E402
import notify  # noqa: E402
import places  # noqa: E402
import prices  # noqa: E402
from checks import check  # noqa: E402
from message import finish  # noqa: E402
from state import LOG_P, load_state, log, now, save_state, seed  # noqa: E402

ROOT = Path(__file__).resolve().parent
RULES_P = ROOT / "alerts.json"
KINDS = kinds.all_kinds()  # {name: Kind}


def conf():
    """alerts.json (settings shared by every search) + where each search sends: its ntfy topic (from the NTFY_TOPIC
    secret) and its Telegram channel (kinds/<name>.json "telegram")."""
    cfg = json.loads(RULES_P.read_text(encoding="utf-8"))
    topic_f = hunt.DATA / "ntfy_topic.txt"  # kept out of git; in GitHub Actions it comes from the NTFY_TOPIC secret
    cfg["ntfy_topic"] = os.environ.get("NTFY_TOPIC") or cfg.get("ntfy_topic") or \
        (topic_f.read_text(encoding="utf-8").strip() if topic_f.exists() else "")
    first = next(iter(KINDS.values()), None)
    cfg["topics"] = {k.name: os.environ.get(f"NTFY_TOPIC_{k.name.upper()}") or k.topic(cfg["ntfy_topic"], k is first)
                     for k in KINDS.values()}
    cfg["tg"] = {k.name: os.environ.get(f"TELEGRAM_CHAT_{k.name.upper()}") or k.cfg.get("telegram") or ""
                 for k in KINDS.values()}
    return cfg


def send(cfg, K, r, tag, toast=False):
    """Step 7: the same text to the search's ntfy topic and Telegram channel (photo + 'Open listing' button)."""
    title, body = finish(r, tag, K)
    if toast:
        notify.toast(title, body, r["url"])
    notify.ntfy(cfg["topics"].get(K.name), title, body, r["url"], tag=K.icon)
    if cfg["tg"].get(K.name):
        notify.telegram(cfg["tg"][K.name], title, body, r["url"], photo=(r.get("imgs") or [None])[0], tag=K.icon)
        time.sleep(1)  # Telegram: at most ~20 posts a minute per channel


# ---------------------------------------------------------------- commands
def cmd_run(args):
    cfg, s = conf(), load_state()
    ks = kinds.enabled()
    cloud = "--cloud" in args or os.environ.get("GITHUB_ACTIONS") == "true"
    print(f"distance points: {len(places.POINTS)} ({', '.join(sorted(places.POINTS))})")  # names only, no coordinates
    t = dt.datetime.now()

    # 1. guard
    q0, q1 = cfg.get("quiet_hours", [1, 7])
    if "--force" not in args:
        if not cloud and q0 <= t.hour < q1:  # in the cloud the cron schedule handles the night
            return print("quiet hours")
        if s.get("pause_until") and t.isoformat() < s["pause_until"]:
            return print(f"paused until {s['pause_until']} after an HTTP error")

    # 2. fetch
    try:
        raw = {K.name: K.fetch() for K in ks}
    except Exception as e:  # noqa: BLE001  (403/429/5xx/timeouts: back off, never hammer)
        h = s.get("backoff_h", 1)
        s["pause_until"] = (t + dt.timedelta(hours=h)).isoformat(timespec="minutes")
        s["backoff_h"] = min(h * 2, 8)
        save_state(s)
        log(f"ERROR {e!r}; pausing {h} h")
        return print(f"error: {e!r}; paused {h} h")
    s["pause_until"], s["backoff_h"] = None, 1

    # 3. parse
    parsed = {K.name: [K.parse(r) for r in raw[K.name]] for K in ks}

    # 4. reference for the P score
    s.pop("price_hist", None)  # old formats ([price, new] pairs)
    s.pop("value_hist", None)
    hist = s.setdefault("value_ref", {})
    for K in ks:
        for r in parsed[K.name]:
            prices.add(hist, r, K)
    for g in hist:  # keep the state small: newest 5000 per kind
        if len(hist[g]) > 5000:
            hist[g] = dict(list(hist[g].items())[-5000:])
    prices.use(prices.load(hist))

    runs = []  # (Kind, pool, new listings, number new, notified)
    for K in ks:
        pool, new_rows, n_new = K.pool(raw[K.name], parsed[K.name], cloud, s)
        runs.append([K, pool, new_rows, n_new, []])
    if not s.get("seeded"):  # very first run: what is online now counts as seen
        n = seed(s, cfg, [(K, pool) for K, pool, *_ in runs])
        save_state(s)
        log(f"seeded {n} existing matches (no notification)")
        return print(f"first run: {n} current matches marked as seen; from now on only new ones notify")

    # 5. check → 6. message → 7. send
    shown = 0
    for run in runs:
        K, pool = run[0], run[1]
        hits = run[4] = check(cfg, s, K, pool)
        for ru, r, tag in hits:
            send(cfg, K, r, tag, toast=shown < cfg.get("max_toasts", 4))
            shown += 1
            s["alerted"][r["id"]] = {"at": now(), "kind": K.name, "rule": ru["name"], "price": r.get("price"),
                                     "unsure": bool(tag)}
            log(f"ALERT {K.name}{' ' + tag if tag else ''} [{ru['name']}] {r['id']} €{r.get('price')} "
                f"{r.get('model') or r['title']!r} {r.get('city')} {r['url']}")
    n_hits = sum(len(x[4]) for x in runs)
    if n_hits > cfg.get("max_toasts", 4):
        notify.toast(f"🔔 +{n_hits - cfg.get('max_toasts', 4)} more alerts", "python -I alert.py log", "")
    if n_hits:
        notify.sound()

    # 8. save
    if cloud:
        day = dt.date.today().isoformat()
        d = s.setdefault("today", {})
        if d.get("date") != day:
            d.clear()
            d.update(date=day, checks=0)
        d["checks"] = d.get("checks", 0) + 1
        for K, pool, new_rows, n_new, hits in runs:
            d[f"{K.name}_new"] = d.get(f"{K.name}_new", 0) + n_new
            d[f"{K.name}_alerts"] = d.get(f"{K.name}_alerts", 0) + len(hits)
        if t.hour >= cfg.get("heartbeat_hour", 21) and s.get("heartbeat") != day and cfg.get("heartbeat", True) and ks:
            per = " · ".join(f"{K.plural}: {d.get(K.name + '_new', 0)} new, {d.get(K.name + '_alerts', 0)} alerts"
                             for K in ks)
            notify.ntfy(cfg["topics"].get(ks[0].name), "✅ " + " and ".join([", ".join(K.label for K in ks[:-1]), ks[-1].label] if len(ks) > 1 else [ks[0].label]) + " alerts running",
                        f"Today: {d['checks']} checks · {per} · AI: {d.get('ai', 0)} lookups.", "", priority=2, tag=None)
            s["heartbeat"] = day
        summary(cfg, runs, s)
    save_state(s)
    print(f"{now()}: " + " · ".join(f"{K.plural}: {len(pool)} newest ({n_new} new), {len(hits)} alerts"
                                    for K, pool, _, n_new, hits in runs))
    for K, *_, hits in runs:
        for ru, r, _ in hits:
            print(f"  ALERT {K.name} [{ru['name']}] €{r.get('price')} {(r.get('model') or r.get('title') or '')[:60]} · "
                  f"{r.get('city')} · {r['url']}")


def summary(cfg, runs, s):
    """Markdown summary shown on the GitHub Actions run page: per kind, the new listings and what happened."""
    out = os.environ.get("GITHUB_STEP_SUMMARY")
    if not out:
        return
    L = [f"## {now()}", ""]
    for K, pool, new_rows, n_new, hits in runs:
        hit = {r["id"]: ru["name"] for ru, r, *_ in hits}
        L += [f"### {K.plural[:1].upper() + K.plural[1:]} · {len(pool)} revisados · {n_new} nuevos desde la revisión anterior · {len(hits)} alertas", ""]
        shown = [r for r in new_rows if K.prefilter(cfg, r, True) or r["id"] in hit]
        if shown:
            cols = [c for c, _ in K.summary_cols(shown[0])]
            L += ["| Anuncio | Precio | " + "".join(f"{c} | " for c in cols) + "Dónde | Resultado |",
                  "|---|---|" + "---|" * len(cols) + "---|---|"]
            for r in shown[:40]:
                ru = K.first_rule(cfg, r)
                res = f"🔔 **{hit[r['id']]}**" if r["id"] in hit else (f"ya avisado ({ru['name']})" if ru else
                                                                      "dañado/accesorio" if r.get("damage") or r.get("accessory") else "no cumple reglas")
                title = (r.get("model") or r.get("title") or "")[:60].replace("|", "/")
                price = "€%.0f" % r["price"] if r.get("price") else "—"
                L.append(f"| [{title}]({r['url']}) | {price} | " + "".join(f"{v} | " for _, v in K.summary_cols(r)) +
                         f"{r.get('city') or '?'} {r.get('km') or 0} km | {res} |")
        match_now = [(ru, r) for r in pool if (ru := K.first_rule(cfg, r))]
        L += ["", f"**Ahora mismo cumplen alguna regla {len(match_now)} de los {len(pool)} anuncios:**", ""]
        L += [f"- [{(r.get('model') or r['title'])[:60]}]({r['url']}) · €{r.get('price') or 0:.0f} · {ru['name']}"
              for ru, r in match_now[:15]]
        L.append("")
    d = s.get("today", {})
    L += [f"Hoy: {d.get('checks', 0)} revisiones · " +
          " · ".join(f"{K.plural}: {d.get(K.name + '_new', 0)} nuevos, {d.get(K.name + '_alerts', 0)} alertas"
                     for K, *_ in runs) + "."]
    with open(out, "a", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def cmd_test(args):
    cfg = conf()
    prices.use(prices.load())
    for K in kinds.enabled():
        rows = K.test_rows()
        rules = K.cfg.get("rules", [])
        by = {ru["name"]: [] for ru in rules}
        for r in rows:
            ru = K.first_rule(cfg, r)
            if ru:
                by[ru["name"]].append(r)
        print(f"\n# {K.plural}: {len(rows)} listings")
        for name, rs in by.items():
            print(f"\n## {name}: {len(rs)} would match")
            for r in sorted(rs, key=lambda r: r.get("price") or 0)[:6]:
                t, b = finish(r, "", K)
                seen = ", ".join(str(x) for x in (r.get("first_seen") or r.get("date"), r.get("near")) if x)
                print(f"  €{r.get('price') or 0:>5.0f}  {b.replace(chr(10), ' | ')}  ({seen})  {r['url']}")


def cmd_toast(args):
    t, b, u = "🔔 Prueba · €50", "Iiyama XUB3493WQSU-B1\n34\" UWQHD 75Hz · Utrecht 3 km", "https://www.marktplaats.nl"
    ok = notify.toast(t, b, u)
    notify.sound()
    print("toast sent" if ok else "toast FAILED")
    topic = conf().get("ntfy_topic")
    if topic:
        print("phone push sent" if notify.ntfy(topic, t, b, u) else "phone push FAILED")


def cmd_ping(args):
    """One TEST push per kind built by the real formatter (finish), so it shows exactly what a real alert looks like."""
    cfg = conf()
    ok = True
    for K in kinds.enabled():
        r = K.sample()
        if not r:
            continue
        t, b = finish(r, "", K)
        print(t, b, "", sep="\n")
        ok = notify.ntfy(cfg["topics"].get(K.name), t, b + "\n(TEST sample, not a real listing)",
                         "https://www.marktplaats.nl", tag=K.icon) and ok
        if cfg["tg"].get(K.name):
            print(f"telegram {K.name}:", "posted" if notify.telegram(
                cfg["tg"][K.name], t, b + "\n(TEST sample, not a real listing)", "https://www.marktplaats.nl",
                tag=K.icon) else "FAILED")
    print("phone push sent" if ok else "phone push FAILED (is NTFY_TOPIC set?)")


def cmd_example(args):
    """`example <kind>`: post one real current listing (photo, link) to that kind's Telegram channel and ntfy topic,
    marked EXAMPLE: the cheapest that matches a rule now, else the cheapest that passes the filters. One fetch,
    nothing is marked as alerted."""
    cfg, K = conf(), kinds.get(args[0] if args else "speaker")
    prices.use(prices.load())
    rows = [K.parse(r) for r in K.fetch()]
    hits = sorted([r for r in rows if K.first_rule(cfg, r)], key=lambda r: r.get("price") or 0)
    rest = sorted([r for r in rows if r.get("price") and K.prefilter(cfg, r, False)], key=lambda r: r["price"])
    r = (hits or rest or [None])[0]
    if not r:
        return print(f"{K.name}: {len(rows)} listings, none usable for an example")
    print(f"{K.name}: {len(rows)} listings, {len(hits)} match a rule; example: €{r.get('price')} {r['title'][:60]} {r['url']}")
    note = "\n(EXAMPLE: a real listing" + ("" if hits else " that does not match the alert rules") + ")"
    t, b = finish(r, "", K)
    notify.ntfy(cfg["topics"].get(K.name), t, b + note, r["url"], tag=K.icon)
    if cfg["tg"].get(K.name):
        print("telegram:", "posted" if notify.telegram(cfg["tg"][K.name], t, b + note, r["url"],
                                                        photo=(r.get("imgs") or [None])[0], tag=K.icon) else "FAILED")


def cmd_post(args):
    """`post <kind> <id> [<id> …]`: post these listings (ids like m2471854064) to the kind's Telegram channel as
    normal alerts, e.g. ones alerted before the channel existed. Looks for them in the newest pages around the
    first centre of the search's area (30 per page, paced, at most 6 pages)."""
    cfg, K = conf(), kinds.get(args[0])
    want = {a.strip() for a in " ".join(args[1:]).replace(",", " ").split()}
    prices.use(prices.load())
    p0, found = K.search_params()[0], {}
    for page in range(6):
        if not want - set(found):
            break
        kinds.base.pace()
        city, km = next(iter(places.area(K).items()))
        j = hunt.mp_get(dict(p0, limit=30, offset=page * 30, postcode=hunt.CFG["centers"][city],
                             distanceMeters=int(km * 1000)))
        for x in j.get("listings") or []:
            r = hunt.mp_row(x)
            if r["id"] in want:
                r["near"] = city
                found[r["id"]] = K.parse(K.prepare(r))
    for i in want - set(found):
        print(f"{i}: not found in the newest pages")
    for i, r in found.items():
        t, b = finish(r, "", K)
        ok = cfg["tg"].get(K.name) and notify.telegram(cfg["tg"][K.name], t, b, r["url"],
                                                        photo=(r.get("imgs") or [None])[0], tag=K.icon)
        print(f"{i} €{r.get('price')} {r['title'][:50]}:", "posted" if ok else "FAILED")
        time.sleep(1)


def cmd_tg_chats(args):
    """Channels the Telegram bot was added to, to fill kinds/<name>.json "telegram" (only channel/group ids and titles
    are printed: the run log of a public repo is public)."""
    chats = notify.telegram_chats()
    for cid, typ, title in chats:
        print(f"{cid}  {typ:10}  {title}")
    if not chats:
        print("no channels yet: add the bot as admin to each channel, post one message there, then run again")


def cmd_seed(args):
    s, cfg = load_state(), conf()
    print(f"{seed(s, cfg, [(K, K.test_rows()) for K in kinds.enabled()])} matches marked as seen")
    save_state(s)


def cmd_log(args):
    lines = LOG_P.read_text(encoding="utf-8").splitlines() if LOG_P.exists() else []
    print("\n".join(lines[-30:]) or "no alerts yet")


if __name__ == "__main__":
    if sys.stdout:  # None under pythonw (scheduled task)
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    try:
        {"run": cmd_run, "test": cmd_test, "toast": cmd_toast, "ping": cmd_ping, "seed": cmd_seed, "log": cmd_log,
         "tg-chats": cmd_tg_chats, "example": cmd_example, "post": cmd_post}[cmd](sys.argv[2:])
    except Exception:  # noqa: BLE001  (scheduled runs have no console: keep the traceback)
        import traceback
        log("CRASH " + traceback.format_exc().replace("\n", " | "))
        raise
