"""Home stereo speakers, a pair for a turntable: passive bookshelf / floorstanding (need an amplifier) and active
(powered) pairs. Portable Bluetooth, party/PA, smart speakers, subwoofers, surround sets, computer and car speakers,
single speakers and accessories are skipped. Parsing from the title, description and Marktplaats' attributes
(type, brand)."""
import re

import db
from .base import GREEN, ORANGE, RED, Kind as Base

EXCL_TYPE = {"Draagbare speaker", "Party speaker", "Slimme speaker", "Subwoofer", "Center speaker", "Surroundset"}
EXCL = re.compile(
    r"draagbare?|portable|\bjbl (go|clip|flip|charge|xtreme|boombox)|bose soundlink|marshall (emberton|willen|stanmore|"
    r"acton|woburn|middleton|kilburn|tufton)|ultimate ears|\bue boom|megaboom|wonderboom|soundcore|"
    r"bluetooth (speaker|luidspreker|box)|muziekbox|musicbox|"
    r"party ?(speaker|box)|partybox|\bpa[- ]?(speaker|luidspreker|set|box|systeem)\b|\bdj\b|karaoke|\beon\b|thump|"
    r"alto (pro|ts)|\bdap\b|behringer|\brcf\b|db technologies|electro-?voice|\bhk audio|ibiza|gitaar|basversterker|"
    r"mackie srm|fun generation|"
    r"\bsonos\b|homepod|echo (dot|studio|show)|google (home|nest)|nest (audio|mini)|alexa|musiccast|citation|"
    r"subwoofer|\bsub\b|center ?(speaker|luidspreker|kanaal)|centerspeaker|surround|5\.1|7\.1|home ?cinema|soundbar|"
    r"thuisbioscoop|atmos|"
    r"logitech|creative|pc ?speaker|computer ?speaker|multimedia|companion|soundsticks|speakers? voor (pc|laptop)|"
    r"\bauto\b|autospeaker|auto ?luidspreker|inbouw|plafond|in-?ceiling|in-?wall|car ?audio|kenwood kfc|pioneer ts-|"
    r"beugel|standaards?\b|speaker ?stands?|\bstands?\b|kabels?\b|\bunits?\b|conussen|grill|front ?doek|onderdelen|"
    r"koptelefoon|headphones?|oordopjes|earbuds|gehoorapparat|speakerphone|conference|"
    r"\b(1|een|één|enkele?|losse?) (luidspreker|speaker|box)\b|\bsingle speaker|\bper stuk\b|"
    r"\b[3-9] ?(x|stuks)\b|\b1 ?x\b|"
    r"handleiding\w*|manual|\bmidrange\b|\bfilters?\b|frontjes|fronten|basluidspreker|zeppelin|ipod|iphone|\bdock\b|on stage|"
    r"\bbag\b|\btas\b|hoes|flightcase|statief|statieven|airpods|draadlo(os|ze) speaker|chromecast|\bplaylist\b|viera|\btv ?speakers?\b|te huur|verhuur|satellie?te?n?\b|"
    r"\b(woofers?|tweeters?|midrange|middentoners?|drivers?)\b(?!.*\b(luidsprekers|speakers|boxen)\b)",
    re.I)
WANTED = re.compile(r"\b(gezocht|gevraagd|ruilen|inkoop)\b", re.I)
ACTIVE = re.compile(r"\bactie(f|ve)\b|\bactive\b|powered|ingebouwde versterker|studio ?monitor|\bkrk\b|\brokit|yamaha hs|"
                    r"jbl (30[5-8]|104|lsr)|\badam\b|genelec|presonus|\beris\b|m-?audio|mackie cr|edifier|audioengine|"
                    r"kanto|klipsch (r-?\d+pm|the fives|the sevens)|fluance ai|ruark|audio pro|"
                    r"kef (lsx|ls50 wireless|egg|x300)|argon (forte|alto)|wireless (speakers?|luidsprekers?)|"
                    r"beolab", re.I)
FLOOR = re.compile(r"vloerstaande?|floor ?stand|floorstand|zuil|torens?\b|staande (luidsprekers|speakers|boxen)|tower", re.I)
SHELF = re.compile(r"boekenplank|boekenkast|bookshelf|standmount|compacte? (luidsprekers|speakers|boxen)|"
                   r"monitor ?speakers?|\bls3/5a\b", re.I)
VINTAGE = re.compile(r"vintage|retro|klassiek|jaren ?[5-9]0|\b19[5-9]\d\b|seventies|eighties|beovox|technics sb|pioneer cs|"
                     r"philips 22|celestion ditton|kef (celeste|coda|corelli|cantor|chorale|concerto)|jbl (l\d{2,3}|century)|"
                     r"marantz imperial|sansui (sp|j)|akai sw|wharfedale (denton|linton|dovedale|glendale|teesdale)", re.I)
PHONO = re.compile(r"phono[- ]?(ingang|input|voorversterker)|platenspeler ?(ingang|aansluiting)|turntable input", re.I)
YEAR = re.compile(r"\b(19[5-9]\d|20[0-2]\d)\b")

TOP = r"bowers|b ?& ?w\b|\bb&w|\bkef\b|\bdali\b|q ?acoustics|wharfedale|monitor audio|tannoy|focal|\belac\b|dynaudio|" \
      r"klipsch|\bpolk\b|\bmission\b|spendor|harbeth|proac|sonus faber|triangle|canton|bang ?& ?olufsen|\bb ?& ?o\b|" \
      r"beovox|beolab|cabasse|quadral|rogers|\blinn\b|\bnaim\b|genelec|\badam\b|neumann|kanto|audioengine|celestion|" \
      r"ls3/5a|audio physic|magneplanar|martin ?logan|\bpsb\b|\bkrk\b|yamaha (hs|ns-?1000)|jbl (30[5-8]|lsr|4\d{3}|" \
      r"l\d{2,3}|century)|ruark|audio pro|acoustic energy|\bepos\b|totem|argon|\bquad\b|\bb ?& ?w\b"
MID = r"\bjamo\b|magnat|\bheco\b|mordaunt|infinity|yamaha|technics|onkyo|denon|marantz|teufel|edifier|sansui|" \
      r"pioneer|\bjbl\b|kenwood|\bbose\b|harman|mb quart|\bbic\b|eltax|dynavox|fluance|presonus|m-?audio|mackie|" \
      r"\beris\b|\bsony(?= ss)|\bnad\b|arcam|davone|elipson"
BUDGET = r"\bsony\b|philips|medion|supertech|superteck|\btrust\b|\blg\b|samsung|panasonic|\baiwa\b|grundig|\bakai\b|" \
         r"blaupunkt|\bdenver\b|majority|\bauna\b|fenton|vonyx|skytec|sharp|\bjvc\b"
BRAND_RX = re.compile(rf"({TOP}|{MID}|{BUDGET})", re.I)
TIERS = [(re.compile(TOP, re.I), "top"), (re.compile(MID, re.I), "mid"), (re.compile(BUDGET, re.I), "budget")]
TYPE_EN = {"shelf": "bookshelf", "floor": "floorstanding", "active": "active", "passive": "passive"}
NAMES = {"b&w": "B&W", "b & w": "B&W", "bowers": "B&W", "kef": "KEF", "b&o": "B&O", "b & o": "B&O", "bang & olufsen": "B&O",
         "bang&olufsen": "B&O", "krk": "KRK", "jbl": "JBL", "nad": "NAD", "psb": "PSB", "q acoustics": "Q Acoustics",
         "qacoustics": "Q Acoustics", "beovox": "B&O", "beolab": "B&O", "jvc": "JVC", "lg": "LG"}

LIGHT, HEAVY = "light", "heavy"
DAMAGE_EN = [(re.compile(a, re.I), b, c) for a, b, c in [
    (r"\bkras\w*|scratch\w*|beschadig\w*|deukje|lakschade|houtschade|gebruikssporen", "scratches", LIGHT),
    (r"deuk in (de )?(conus|dome|tweeter|dustcap|stofkap)|ingedeukt\w*", "dented cone/dome", LIGHT),
    (r"(rand|randen|rubber|foam|surround|ophanging)\w* (is |zijn )?(vergaan|verrot|kapot|gescheurd|scheur)|"
     r"foam rot|rotte? (rand|foam)", "rotten surround (repair kit ~€25)", LIGHT),
    (r"\bkraakt|\bkraak\w*|\bruis\w*|\bbrom\w*|crackl\w*|\bhum\b", "crackle / hum", LIGHT),
    (r"(fronts?|grill\w*|doek)\s*(ontbreekt|ontbreken|mist|missen|weg|kapot)|zonder (front|grill|doek)", "missing grilles", LIGHT),
    (r"(tweeter|hoge? tonen|woofer|middentoner|conus)\w* (is |zijn )?(kapot|defect|stuk|doorgebrand|gescheurd|werkt niet|doet het niet)|"
     r"blown (tweeter|woofer)", "broken driver", HEAVY),
    (r"(één|1|een) (van de )?(speaker|luidspreker|box)\w* (werkt|doet) (het )?niet|alleen (de )?(linker|rechter)", "one speaker dead", HEAVY),
    (r"voor onderdelen|for parts|\bdefect\b|werkt niet|\bkapot\b|\bstuk\b|niet werkend", "broken / for parts", HEAVY),
]]


def brand_of(r):
    b = (r.get("attrs") or {}).get("brand") or ""
    title = r.get("title") or ""
    if not b or b.lower().startswith(("overig", "other", "onbekend")):
        m = BRAND_RX.search(f"{title} {(r.get('desc') or '')[:200]}")
        b = m.group(1) if m else ""
    b = re.sub(r"\s*\(.*\)", "", b).strip()  # "Bowers & Wilkins (B&W)"
    s = f"{b} {title}"
    tier = next((t for rx, t in TIERS if rx.search(s)), "unknown")
    name = NAMES.get(b.lower(), NAMES.get(b.lower().replace(" ", ""), b if b.isupper() and len(b) <= 4 else b.title()))
    if name.lower().startswith("bowers"):
        name = "B&W"
    return name, tier


# Connections named in the listing (a 'geen bluetooth' style negation in front cancels it)
IO = [
    ("RCA", re.compile(r"\brca\b|tulp(stekker|ingang|kabel)?s?\b|cinch", re.I)),
    ("XLR", re.compile(r"\bxlr\b", re.I)),
    ("TRS", re.compile(r"\btrs\b|jack ?6[,.]35?|6[,.]35 ?mm|grote jack", re.I)),
    ("3.5 mm", re.compile(r"3[,.]5 ?mm|mini ?-?jack|\baux\b", re.I)),
    ("optical", re.compile(r"optisch|optical|toslink", re.I)),
    ("USB", re.compile(r"\busb\b", re.I)),
    ("HDMI ARC", re.compile(r"\bhdmi\b", re.I)),
    ("phono", PHONO),
    ("Power Link", re.compile(r"power ?link", re.I)),
]
WIRELESS = [("Bluetooth", re.compile(r"bluetooth|aptx|\bbt\b|\d ?bt\b", re.I)),
            ("Wi-Fi", re.compile(r"wi-?fi|airplay|chromecast|spotify connect", re.I))]
PAIR = re.compile(r"luidsprekers|speakers|boxen|speakerset|\bset\b|\bpaar\b|\b2 ?x\b|\btwee\b|2 stuks", re.I)
GADGET = re.compile(r"bl[ue]{2} ?tooth|controller|\btrust\b|wireless|draadlo|waterdicht|waterbestendig|water resistant|outdoor|\bipx|licht|led\b|"
                    r"gaming|wekker|spraak|\bmini\b|laptop|\bpc\b|computer|usb", re.I)
BANANA = re.compile(r"banaan|banana|binding ?posts?|schroefklem", re.I)
# Inputs of common active models, for listings that do not name them (first match wins)
MODEL_IO = [
    (r"edifier r1280dbs?\b", ("RCA", "optical"), ("Bluetooth",)),
    (r"edifier r(1700bt|1855db|2000db)", ("RCA",), ("Bluetooth",)),
    (r"edifier r(1280t|980t|1700|1000)", ("RCA",), ()),
    (r"rokit.{0,12}\b(g[123]|rpg2|rp\d)\b", ("XLR", "TRS", "RCA"), ()),
    (r"\bkrk\b|rokit", ("XLR", "TRS"), ()),
    (r"yamaha hs ?[34]\b", ("TRS", "RCA", "3.5 mm"), ()),
    (r"yamaha hs", ("XLR", "TRS"), ()),
    (r"jbl (lsr ?)?30[5-8]|jbl lsr", ("XLR", "TRS"), ()),
    (r"\badam\b", ("XLR", "RCA"), ()),
    (r"genelec", ("XLR",), ()),
    (r"\beris\b", ("TRS", "RCA", "3.5 mm"), ()),
    (r"m-?audio (bx|av)", ("TRS", "RCA"), ()),
    (r"mackie cr", ("TRS", "RCA", "3.5 mm"), ()),
    (r"kef lsx", ("optical", "3.5 mm"), ("Wi-Fi", "Bluetooth")),
    (r"kanto (yu|ora)", ("RCA", "3.5 mm", "USB"), ("Bluetooth",)),
    (r"audioengine a[25]", ("RCA", "3.5 mm"), ()),
    (r"klipsch (the )?(fives|sevens|nines)", ("HDMI ARC", "phono", "optical", "USB"), ("Bluetooth",)),
    (r"beolab", ("Power Link",), ()),
    (r"audio pro|ruark", (), ("Bluetooth",)),
]
MODEL_IO = [(re.compile(x, re.I), i, w) for x, i, w in MODEL_IO]


def _said(rx, t):
    for m in rx.finditer(t):
        if not db.NEG.search(t[max(0, m.start() - 35):m.start()]):
            return True
    return False


def connections(r):
    """(wired inputs, wireless) from the listing text, the AI answer and known models."""
    t = f"{r.get('title') or ''} {r.get('desc') or ''}"
    ins = [n for n, rx in IO if _said(rx, t)]
    wl = [n for n, rx in WIRELESS if _said(rx, t)]
    a = r.get("ai") or {}
    ins += [x for x in (a.get("inputs") or []) if isinstance(x, str)]
    wl += [x for x in (a.get("wireless") or []) if isinstance(x, str)]
    s = f"{r.get('brand') or ''} {r.get('title') or ''}"
    if m := next((m for m in MODEL_IO if m[0].search(s)), None):
        ins += m[1]
        wl += m[2]
    norm = lambda L: list(dict.fromkeys(x.strip() for x in L if x.strip()))
    return norm(ins), norm(wl)


class Kind(Base):
    DAMAGE_EN = DAMAGE_EN
    UNSURE = "❓ Type unknown and could not be checked"
    AI_COPY = ("type", "year")

    # ---------------------------------------------------------------- parsing
    def parse(self, r):
        r = dict(r)
        t = f"{r.get('title') or ''} {r.get('desc') or ''}"
        at = (r.get("attrs") or {}).get("type") or ""
        r["excluded"] = at in EXCL_TYPE or bool(EXCL.search(r.get("title") or ""))
        if not r.get("type"):
            r["type"] = ("active" if ACTIVE.search(t) or at == "Studiomonitor" else
                         "floor" if FLOOR.search(t) or at == "Vloerstaande luidspreker" else
                         "shelf" if SHELF.search(t) or at == "Boekenplank luidspreker" else "passive")
        r["vintage"] = bool(VINTAGE.search(t))
        r["phono"] = bool(PHONO.search(t))
        r["brand"], r["tier"] = brand_of(r)
        if not r.get("year") and (m := YEAR.search(t)):
            r["year"] = int(m.group(1))
        r["cond"] = (r.get("attrs") or {}).get("condition")
        found = []
        for rx, en, lvl in DAMAGE_EN:
            for m in rx.finditer(t):
                if not db.NEG.search(t[max(0, m.start() - 35):m.start()]):
                    found.append(en)
                    break
        if r["cond"] == "Niet werkend" and "broken / for parts" not in found:
            found.append("broken / for parts")
        r["damage"] = ", ".join(found) or None
        return r

    # ---------------------------------------------------------------- rules
    def prefilter(self, cfg, r, warn):
        """Only home stereo pairs: no portable/party/smart speakers, subs, surround sets, singles, accessories."""
        if r.get("excluded"):
            return False
        t = f"{r.get('title') or ''} {r.get('desc') or ''}"
        if WANTED.search(t):
            return False
        # cheap / no-name: the title must say it is a pair of speakers and not a portable gadget
        title = r.get("title") or ""
        if r.get("tier") in ("budget", "unknown") and (not PAIR.search(title) or GADGET.search(title)):
            return False
        return not (self.cfg.get("none") and re.search(self.cfg["none"], t, re.I))

    def classify_damage(self, r):
        heavy = {e for _, e, lv in DAMAGE_EN if lv == HEAVY}
        return "heavy" if set((r.get("damage") or "").split(", ")) & heavy else "light"

    # ---------------------------------------------------------------- value
    def new_price(self, r):
        """What an equivalent pair costs new today: bookshelf top €500 / mid €250 / budget €90 / unknown €180;
        floorstanding €1200 / €500 / €200 / €400; active €450 / €220 / €100 / €200; passive of unknown size as
        bookshelf × 1.3."""
        tier = r.get("tier") or "unknown"
        typ = r.get("type") or "passive"
        table = {"shelf": (500, 250, 90, 180), "floor": (1200, 500, 200, 400), "active": (450, 220, 100, 200)}
        i = ("top", "mid", "budget", "unknown").index(tier)
        if typ == "passive":
            return round(table["shelf"][i] * 1.3)
        return table.get(typ, table["shelf"])[i]

    def year(self, r):
        if r.get("vintage") and not r.get("year"):
            return 1985
        return super().year(r)

    def usable_ref(self, r):
        p = r.get("price")
        return bool(p and p >= 5 and (r.get("ptype") or "") not in ("SEE_DESCRIPTION", "RESERVED")
                    and not r.get("damage") and self.prefilter({}, r, True))

    # ---------------------------------------------------------------- push layout
    def facts(self, r):
        a = r.get("ai") or {}
        typ = a.get("type") if a.get("type") in TYPE_EN else r.get("type")
        return {"brand": r.get("brand") or "", "type": typ, "vintage": r.get("vintage"), "year": a.get("year") or r.get("year"),
                "tier": r.get("tier"), "phono": r.get("phono"), "power": (r.get("attrs") or {}).get("power"), "guess": False}

    def headline_bits(self, f, r):
        return [(f["brand"] or "Speakers", 0), (TYPE_EN.get(f["type"], ""), 0), ("vintage" if f["vintage"] else "", 1),
                ("pair", 2)]

    def spec_bits(self, f, r):
        typ = f["type"]
        name = {"shelf": "passive bookshelf", "floor": "passive floorstanding"}.get(typ, TYPE_EN.get(typ, "speakers"))
        amp = "no amp needed" if typ == "active" else "needs an amp"
        return [name, amp, "phono input" if f["phono"] else "",
                (f["power"] or "").replace("Minder dan", "<").replace(" tot ", "–").replace(" of meer", "+"),
                "vintage" if f["vintage"] else "", str(f["year"] or "")]

    def notes(self, r):
        """How it connects (wired inputs, Bluetooth / Wi-Fi) and how a turntable plugs in."""
        a = r.get("ai") or {}
        typ = a.get("type") if a.get("type") in TYPE_EN else r.get("type")
        ins, wl = connections(r)
        t = f"{r.get('title') or ''} {r.get('desc') or ''}"
        if typ != "active":
            wire = "speaker cable from an amp" + (" (banana plugs)" if BANANA.search(t) else "")
            line = "🔌 Wired: " + wire + (" · " + ", ".join(wl) if wl else " · no Bluetooth")
            deck = "🎵 Turntable → amp with phono input (or a €25–50 preamp) → these"
            return [line, deck]
        line = "🔌 " + ("Wired: " + ", ".join(i for i in ins if i != "phono") if [i for i in ins if i != "phono"]
                        else "Wired inputs not stated") + (" · " + ", ".join(wl) if wl else " · no Bluetooth mentioned")
        if "phono" in ins or r.get("phono"):
            deck = "🎵 Turntable plugs straight in (phono input)"
        elif "Power Link" in ins:
            deck = "🎵 B&O Power Link input: ask how to connect, often needs an adapter"
        elif "RCA" in ins:
            deck = "🎵 Turntable: RCA cable (+ phono preamp if the deck has none)"
        elif {"XLR", "TRS"} & set(ins):
            deck = "🎵 Turntable: phono preamp + RCA→XLR/TRS cable (~€10)"
        elif "3.5 mm" in ins:
            deck = "🎵 Turntable: RCA→3.5 mm cable (+ phono preamp if the deck has none)"
        else:
            deck = "🎵 Ask which inputs it has (RCA is easiest for a turntable)"
        return [line, deck]

    def quality_dot(self, f, r):
        """Top brand 🟢, mid 🟠, budget / unknown 🔴."""
        return {"top": GREEN, "mid": ORANGE}.get(f["tier"], RED)

    def summary_cols(self, r):
        return [("Tipo", TYPE_EN.get(r.get("type"), "?")), ("Marca", r.get("brand") or "?")]

    def sample(self):
        return self.parse({"title": "KEF Q350 boekenplank luidsprekers (set)", "price": 90, "ptype": "FIXED", "cat": 38,
                           "attrs": {"brand": "KEF", "type": "Boekenplank luidspreker"}, "city": "Amsterdam",
                           "km": 2.1, "desc": "Mooie set, klein krasje op de zijkant.", "id": "sample"})
