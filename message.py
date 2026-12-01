"""Message: turns one listing into the push text (title + lines), the same for ntfy and Telegram.

  🔊 P93 · €30 · Kenwood passive pair          title: value percentile · price · headline (kind.headline_bits)
  ⚠️ Light damage: scratches ⚠️                 only if damaged
  🔌 TRS, RCA, 3.5 mm                          kind.notes (speakers: inputs)
  🟠 passive · needs an amp · 60–120 watt      spec line (kind.spec_bits, dot = kind.quality_dot)
  🟢 Worth ~€136 · New €325 (−91%)             price line (prices.fair, dot = price vs worth)
  🔴 Amsterdam · 9.3 km from home 🏠           distance to the nearest point of the kind's "distance_from"

Only facts the listing states (or the AI read from it / the identified model) are shown; unknown = "?".
"""
import ai
import db
import kinds
import places
import prices

GREEN, ORANGE, RED = kinds.base.GREEN, kinds.base.ORANGE, kinds.base.RED
PRIMARY = "Amsterdam"


def fmt_km(k):
    return f"{k:.1f}" if k < 10 else f"{k:.0f}"


def where(r, K):
    """'🟠 Zaandam · 9.6 km from home 🏠': distance to the nearest point of the kind's distance_from (places.py);
    '📍 Zaandam · distance unknown' when the listing has no coordinates (never a distance to a city centre)."""
    city = r.get("city") or "?"
    k, name = places.distance(r, K)
    if name is None:
        return f"📍 {city} · distance unknown"
    return f"{dist_dot(k, r, K)} {city} · {fmt_km(k)} km from {places.LABEL.get(name, name)}"


def dist_dot(km, r, K):
    """🟢 < 3 km, 🟠 < 6 km, 🔴 further around Amsterdam; a listing found only around another centre gets limits
    shrunk by its radius (Utrecht 6 km / Amsterdam 15 km = ×0.4 → 🟢 < 1.2 km, 🟠 < 2.4 km)."""
    s = 1.0
    near = ((r or {}).get("near") or "").split(",")
    a = places.area(K)
    if near[0] and PRIMARY not in near and near[0] in a and PRIMARY in a:
        s = a[near[0]] / a[PRIMARY]
    return GREEN if km < 3 * s else ORANGE if km < 6 * s else RED


def price_dot(p, fair_v):
    """🟢 at most 60 % of the estimated value, 🟠 up to 90 %, 🔴 above."""
    if p is None or not fair_v:
        return ORANGE
    q = p / fair_v
    return GREEN if q <= 0.6 else ORANGE if q <= 0.9 else RED


LINE = 36  # characters that fit on one line of the ntfy notification on the phone
TITLE_W = 35  # columns after the icon the app adds; the title is bold, so fewer fit: measured on the phone,
#               '…QLED ·' (37 columns) still fit but the ⛔ after it (39) wrapped to a second line


def width(s):
    """Columns a string takes on the phone: emoji and symbols like ⚠️ ⛔ count double, the invisible emoji
    variation selector counts zero."""
    return sum(0 if c in "️‍" else 2 if ord(c) >= 0x1F000 or c in "⚠⛔❓✅⭐⚡" else 1 for c in s)


def headline(f, K, r, room):
    """Short title part from the kind's headline_bits (brand + the facts that matter most), dropping the least
    important ones to fit `room` columns ('LG 55" 4K NanoCell Smart', 'MSI 34" ultrawide USB‑C')."""
    bits = [(x, k) for x, k in K.headline_bits(f, r) if x]
    while width(" ".join(x for x, _ in bits)) > room and any(k for _, k in bits):
        worst = max(k for _, k in bits)
        bits = [(x, k) for x, k in bits if k != worst]
    return " ".join(x for x, _ in bits)[:room]


def spec_line(f, K, r):
    """'🟢 34" · 3440×1440 (UWQHD) · 100Hz · VA · USB‑C 65W · curved' / '🟢 55" · 4K · OLED · Smart · 2018'
    (may wrap to a second line on the phone)."""
    return K.quality_dot(f, r) + " " + " · ".join(x for x in K.spec_bits(f, r) if x)


def price_line(r, K, sev):
    """'🟢 Worth ~€241 · New €400 (−88%)', always one phone line: the estimated second-hand value ('~': our own
    estimate, not a real price), then the real new price (models.json / the AI / the new-today estimate) and how far
    the asking price is below it. The discount is dropped if the line would still not fit."""
    p = r.get("price")
    real = r.get("new_price")  # the identified model's price (models.json / the AI); else our estimate: "~"
    new = real or prices.new_of(r, K)
    f = prices.fair(r, K, sev)
    parts = [f"Worth ~€{f:.0f}"] if f else []
    if new:
        d = round((1 - p / new) * 100) if p else None
        parts.append(f"New {'' if real else '~'}€{new:.0f}" + (f" (−{d}%)" if d and d > 0 else ""))
    if not parts:
        return ""
    out = price_dot(prices.eff_price(r), f) + " " + " · ".join(parts)
    return out if width(out) <= LINE else out.split(" (−")[0]


def bids(r):
    """Only when somebody already bid (rare: listings are checked within 10 minutes of being posted)."""
    if not (r.get("n_bids") and r.get("top_bid")):
        return ""
    n = r["n_bids"]
    return f"{n} bid{'s' if n > 1 else ''} already · highest €{r['top_bid']:.0f}"


def damage_line(r, K, sev):
    """'⚠️ Light damage: dead pixels ⚠️' / '⛔ Badly broken: cracked screen ⛔', always one phone line."""
    en = K.damage_en(r, sev, db.NEG) or "check the listing"
    sym, lab = ("⛔", "Badly broken") if sev == "heavy" else ("⚠️", "Light damage")
    room = LINE - width(f"{sym} {lab}:  {sym}")  # one phone line, so the closing symbol never wraps alone
    while width(en) > room and ", " in en:  # drop the least important faults first
        en = en.rsplit(", ", 1)[0]
    if width(en) > room:
        en = en[:room - 1].rstrip(" ,") + "…"
    return f"{sym} {lab}: {en} {sym}"


def finish(r, tag, K):
    """Title 'P93 · €150 · LG 55" 4K NanoCell Smart [❓]' (the app adds the kind's icon; damage ⚠️/⛔ goes only
    on the line right under it), then one line each: damage (only if any), bids (only if any), specs, price,
    distance, and the AI / not-sure notes."""
    K = kinds.get(K)
    sev = K.severity(r)
    f = K.facts(r)
    p = r.get("price")
    price = f"€{p:.0f}" if p else "free" if r.get("ptype") == "FREE" else "no price"
    head = f"{prices.tag(prices.REF, r, K, sev) or 'P?'} · {price} · "
    room = TITLE_W - width(head) - (3 if tag else 0)  # ' ❓'
    title = head + headline(f, K, r, room)
    dmg = damage_line(r, K, sev) if sev else ""
    if tag:
        title += " ❓"
    a = ai.line(r)
    if tag and not r.get("ai"):
        a = K.UNSURE
    elif tag:
        a = (a + "\n" if a else "") + "❓ The AI is not fully sure: have a look"
    lines = [dmg, *K.notes(r), bids(r), spec_line(f, K, r), price_line(r, K, sev), where(r, K), a]
    return title, "\n".join(x for x in lines if x)

