"""Bikes for getting around Amsterdam (city / omafiets / hybrid), plus road, gravel, MTB and e-bikes when they are
real steals. Parsing from the title, description and Marktplaats' attributes (brand, frameHeight, properties)."""
import re

import db
from .base import GREEN, ORANGE, RED, Kind as Base

TYPE_BY_CAT = {461: "oma", 447: "city", 453: "city", 1916: "city", 454: "hybrid", 448: "hybrid", 464: "race",
               460: "mtb", 451: "city"}
TYPE_EN = {"oma": "omafiets", "city": "city bike", "hybrid": "hybrid", "race": "road bike", "gravel": "gravel",
           "mtb": "MTB"}
# brands: top = solid Dutch city bikes and serious sports brands (hold value, parts everywhere)
TOP = r"gazelle|batavus|sparta|cortina|koga|azor|workcycles|achielle|fongers|giant|trek|cube|specialized|cannondale|" \
      r"scott|merida|canyon|bianchi|ridley|focus|stevens|santos|riese|rose|orbea|bmc|pinarello|colnago|bulls|" \
      r"stromer|riese ?& ?m(ü|u)ller|moustache|qwic|urban arrow|veloretti|pointer|raleigh|look|wilier|eddy merckx|merckx|" \
      r"lapierre|ktm|felt|fuji|boardman|cerv(e|é)lo|de rosa|gios|principia|koga miyata|cinelli|ribble|kona|marin"
MID = r"sensa|jan janssen|vision|peugeot|carrera|motobecane|union|brik|rih|vogue|multi ?cycle|kalkhoff|puch|bsp|hollandia|ampler|amslod|babboe|decathlon|btwin|b'twin|" \
      r"triban|rockrider|elops|van ?moof|cowboy"
BUDGET = r"altec|popal|nogan|mbm|cortini|freedom|crown|qeridoo|dutchid|bikefun|bike fun|amigo|pacific|norta|" \
         r"lifeline|supersuper|huffy"
BRAND_RX = re.compile(rf"\b({TOP}|{MID}|{BUDGET})\b", re.I)
TIER = [(re.compile(rf"^({TOP})$", re.I), "top"), (re.compile(rf"^({MID})$", re.I), "mid"),
        (re.compile(rf"^({BUDGET})$", re.I), "budget")]
RISKY = re.compile(r"van ?moof|cowboy", re.I)  # own parts / app; VanMoof went bankrupt in 2023

EBIKE = re.compile(r"e-?bike|elektrische?|electric|trapondersteuning|\baccu\b|middenmotor|bosch (active|performance|cx)", re.I)
GRAVEL = re.compile(r"gravel|cyclocross|\bcx\b|\bgrx\b|allroad", re.I)
VINTAGE = re.compile(r"vintage|retro|klassiek|jaren ?[6-9]0|\b19[5-9]\d\b|stalen? (frame|racefiets)|\bstaal\b", re.I)
GOOD_GROUP = re.compile(r"\b(105|ultegra|dura.?ace|grx ?[468]\d\d|rival|force|red ?axs|deore|slx|xt|gx|x01)\b", re.I)
CARBON = re.compile(r"\bcarbon\b(?! ?(voor)?vork| fork| zadelpen| stuur| wielen| wheels)", re.I)  # not just a carbon fork
KIDS = re.compile(r"kinderfiets|jongensfiets|meisjesfiets|loopfiets|driewieler|\b(12|14|16|18|20|22|24) ?(inch|\"|”|'')", re.I)
WHEEL = re.compile(r"\b(20|24|26|27[.,]5|28|29) ?(inch|\"|”|''|er\b)", re.I)
FRAME = re.compile(r"(?:frame ?(?:maat|hoogte|grootte)?|framemaat|maat|size)\s*:?\s*(\d{2})(?:[.,]\d)?\s*(?:cm)?\b|"
                   r"\b(\d{2})\s*cm\s*(?:frame|framemaat)|\bframe\s*(\d{2})\b", re.I)
SIZE_LETTER = re.compile(r"\b(?:maat|size|frame)\s*:?\s*(XXS|XS|S|M|L|XL|XXL|small|medium|large)\b", re.I)
MTB_LETTER_CM = {"XXS": 36, "XS": 38, "S": 41, "M": 44, "L": 48, "XL": 52, "XXL": 55}
LETTER_CM = {"XXS": 44, "XS": 48, "S": 51, "M": 54, "L": 57, "XL": 60, "XXL": 63}
GEARS = re.compile(r"\b(\d{1,2})\s*(?:-\s*)?(?:versnellingen|versnelling|speed|sp\b|gears?)|nexus\s*(\d{1,2})|"
                   r"\b([1-3])\s*x\s*(\d{1,2})\b|(\d{1,2})\s*(?:-\s*)?versn", re.I)
ONE_SPEED = re.compile(r"single ?speed|fixie|fixed gear|zonder versnelling|geen versnelling", re.I)
MID_MOTOR = re.compile(r"middenmotor|mid.?motor|bosch|shimano steps|\bsteps\b|yamaha|brose|bafang m", re.I)
HUB_MOTOR = re.compile(r"voorwielmotor|naafmotor|achterwielmotor|voormotor|hub ?motor", re.I)
# no key / lock or "must go today" at a very low price: ask for the purchase receipt (buying a stolen bike is heling)
NO_KEY = re.compile(r"zonder (sleutel|slot)|geen (sleutel|slot)|sleutel (kwijt|weg)|slot (is )?(kapot|stuk)|"
                    r"no key|without key", re.I)

LIGHT = "light"
HEAVY = "heavy"
DAMAGE_EN = [(re.compile(a, re.I), b, c) for a, b, c in [
    (r"lekke? band\w*|band (is )?lek|flat tyre|flat tire", "flat tyre", LIGHT),
    (r"\broest\w*|roestig|\brust\w*", "rust", LIGHT),
    (r"\bkras\w*|scratch\w*|lakschade|beschadigde lak", "scratches", LIGHT),
    (r"ketting (moet|is|loopt)\w*|nieuwe ketting nodig", "chain needs work", LIGHT),
    (r"rem(men)? (moet|moeten|is|zijn|werkt|werken)\w*|remmen afstellen", "brakes need work", LIGHT),
    (r"(licht|verlichting|lamp)\w* (werkt|doet) (het )?niet|zonder (licht|verlichting)", "no lights", LIGHT),
    (r"slag in (het )?wiel|wiel (is )?krom", "buckled wheel", LIGHT),
    (r"versnelling\w* (moet|werkt|doet|is|zijn|slaat|loopt)\w*", "gears need adjusting", LIGHT),
    (r"opknap\w*|onderhoud nodig|moet gemaakt|beetje aandacht|kleine reparatie", "needs a service", LIGHT),
    (r"frame (is )?(gebroken|gescheurd|krom|kapot)|scheur in (het )?frame|cracked frame", "broken frame", HEAVY),
    (r"\b(accu|batterij)('?s)? (is |zijn |werkt |werken |doet |doen )?(het )?"
     r"(niet (meer )?(goed|oké|ok|optimaal|in orde|opladen|laden)|niet meer|defect|kapot|leeg|dood|stuk|slecht|"
     r"versleten|zwak|op\b|aan vervanging toe|moet (worden )?vervangen|vervangen worden|houdt (het )?niet|"
     r"gaat niet (meer )?lang|laadt niet|ontbreekt|gestolen|kwijt|weg\b)|"
     r"(accu|batterij) werkt niet|(zonder|geen|exclusief|excl\.?) (de )?(accu|batterij)|"
     r"(nieuwe|andere) (accu|batterij) (nodig|nodig hebben|vereist)|"
     r"battery (is )?(dead|broken|not working|no good|needs replacing|missing)|no battery|without (a |the )?battery",
     "battery dead / missing", HEAVY),
    (r"motor (is )?(defect|kapot|stuk)|motor werkt niet", "motor broken", HEAVY),
    (r"voor onderdelen|for parts|\bdefect\b|werkt niet|\bkapot\b|\bstuk\b", "broken / for parts", HEAVY),
]]


def brand_of(r):
    b = (r.get("attrs") or {}).get("brand") or ""
    if not b or "," in b or b.lower().startswith(("overig", "other", "onbekend", "merkloos", "omafiets")):
        m = BRAND_RX.search(f"{r.get('title') or ''} {(r.get('desc') or '')[:300]}")
        b = m.group(1) if m else ""
    b = b.strip()
    tier = next((t for rx, t in TIER if rx.match(b)), "unknown") if b else "unknown"
    name = {"vanmoof": "VanMoof", "van moof": "VanMoof", "koga": "Koga", "bmc": "BMC", "rih": "RIH",
            "workcycles": "WorkCycles"}.get(b.lower(), b.title())
    return name, tier


def frame_of(r, typ):
    """(cm, label, lo, hi): a size in the text ('framemaat 57', 'maat L') or Marktplaats' frameHeight range
    ('53 tot 57 cm' → 55, lo 53, hi 57). MTB letter sizes are smaller in cm (L ≈ 48 cm)."""
    fh = (r.get("attrs") or {}).get("frameHeight") or ""
    t = f"{r.get('title') or ''} {r.get('desc') or ''}"
    m = FRAME.search(t)
    if m:
        cm = int(next(g for g in m.groups() if g))
        if 40 <= cm <= 66:
            return cm, f"{cm} cm", cm, cm
    m = SIZE_LETTER.search(t)
    if m:
        s = {"SMALL": "S", "MEDIUM": "M", "LARGE": "L"}.get(m.group(1).upper(), m.group(1).upper())
        cm = (MTB_LETTER_CM if typ == "mtb" else LETTER_CM)[s]
        return cm, f"size {s}", cm, cm
    if n := re.findall(r"\d{2}", fh):
        lo, hi = int(n[0]), int(n[-1])
        if hi == lo:  # "56 cm of meer"
            hi = 66
        return (lo + hi) / 2 if hi < 66 else lo + 2, fh.replace(" tot ", "–").replace(" of meer", "+"), lo, hi
    return None, "", None, None


def gears_of(r):
    t = f"{r.get('title') or ''} {r.get('desc') or ''}"
    if ONE_SPEED.search(t):
        return 1
    for m in GEARS.finditer(t):
        g = m.groups()
        n = int(g[1] or g[4] or g[0]) if not g[2] else int(g[2]) * int(g[3])
        if 1 <= n <= 36:
            return n
    if "Versnellingen" in str((r.get("attrs") or {}).get("properties") or ""):
        return True  # has gears, count unknown
    return None


class Kind(Base):
    DAMAGE_EN = DAMAGE_EN
    UNSURE = "❓ Type or size unknown and could not be checked"
    AI_COPY = ("type", "frame_cm", "wheel_inch", "gears", "electric", "year")

    # ---------------------------------------------------------------- parsing
    def parse(self, r):
        r = dict(r)
        t = f"{r.get('title') or ''} {r.get('desc') or ''}"
        typ = TYPE_BY_CAT.get(r.get("cat"), "city")
        if typ == "race" and GRAVEL.search(t):
            typ = "gravel"
        if typ == "race" and VINTAGE.search(t):
            r["vintage"] = True
        r.setdefault("type", typ)
        r["electric"] = r.get("cat") == 451 or bool(EBIKE.search(r.get("title") or "")) or r.get("electric") or None
        if r["electric"]:
            r["motor"] = "mid" if MID_MOTOR.search(t) else "hub" if HUB_MOTOR.search(t) else None
        r["brand"], r["tier"] = brand_of(r)
        if not r.get("frame_cm"):
            r["frame_cm"], r["frame_s"], r["frame_lo"], r["frame_hi"] = frame_of(r, r["type"])
        elif not r.get("frame_lo"):  # size from the AI
            r["frame_lo"] = r["frame_hi"] = r["frame_cm"]
            r["frame_s"] = r.get("frame_s") or f"{r['frame_cm']:g} cm"
        r["gears"] = r.get("gears") or gears_of(r)
        if m := WHEEL.search(t):
            r["wheel_inch"] = float(m.group(1).replace(",", "."))
        r["groupset"] = (m.group(1) if (m := GOOD_GROUP.search(t)) else None)
        r["carbon"] = bool(CARBON.search(t))
        r["kids"] = bool(KIDS.search(r.get("title") or "")) or (r.get("wheel_inch") or 28) < 26 and typ != "mtb"
        r["no_key"] = bool(NO_KEY.search(t))
        r["cond"] = (r.get("attrs") or {}).get("condition")
        found = []
        for rx, en, lvl in DAMAGE_EN:
            for m in rx.finditer(t):
                if not db.NEG.search(t[max(0, m.start() - 35):m.start()]):
                    found.append(en)
                    break
        r["damage"] = ", ".join(found) or None
        return r

    # ---------------------------------------------------------------- rules
    def prefilter(self, cfg, r, warn):
        """No kids' bikes, wanted ads, rentals or shop 'from €99' ads."""
        if r.get("kids"):
            return False
        t = f"{r.get('title') or ''} {r.get('desc') or ''}"
        return not (self.cfg.get("none") and re.search(self.cfg["none"], t, re.I))

    def special(self, key, value, r):
        if key == "has_gears":
            g = r.get("gears")
            return not value or g is True or (isinstance(g, int) and not isinstance(g, bool) and g >= 3)
        if key == "good_parts":
            return not value or bool(r.get("groupset") or r.get("carbon"))
        if key == "clean":
            return not value or not r.get("damage")
        return None

    def first_rule(self, cfg, r):
        """Frame size for the rider (kinds/bike.json frame_cm: {type: [min, max]}): the listing's size (or its
        Marktplaats range) must reach at least 1 cm into the limits ('53 tot 56' is too small, '53 tot 57' may fit);
        an unknown size only passes for men's bikes (453 herenfietsen: usually 57 cm or more)."""
        lim = (self.cfg.get("frame_cm") or {}).get(r.get("type") or "city")
        lo, hi = r.get("frame_lo"), r.get("frame_hi")
        if lim and lo and not (lo <= lim[1] and hi >= lim[0] + 1):
            return None
        if lim and not lo and r.get("cat") != 453:
            return None
        return super().first_rule(cfg, r)

    def classify_damage(self, r):
        heavy = {e for _, e, lv in DAMAGE_EN if lv == HEAVY}
        return "heavy" if set((r.get("damage") or "").split(", ")) & heavy else "light"

    # ---------------------------------------------------------------- value
    def new_price(self, r):
        """What an equivalent bike costs new today (NL prices): city €700, omafiets €650, hybrid €850, road €1300,
        gravel €1500, MTB €900; × brand (top 1, mid 0.75, budget 0.45, unknown 0.65); city bikes without gears × 0.8;
        road/gravel/MTB with a good groupset × 1.25, carbon × 1.5; vintage road bikes €600.
        E-bikes: mid motor €2600, hub motor €1500, unknown €2000, × brand × 0.7 (battery wear); VanMoof / Cowboy €2300 × 0.6."""
        typ = r.get("type") or "city"
        tier = {"top": 1.0, "mid": 0.75, "budget": 0.45}.get(r.get("tier"), 0.65)
        if r.get("electric"):
            if RISKY.search(r.get("brand") or ""):
                return round(2300 * 0.6)
            # × 0.7: a used battery has lost part of its range (a new one costs €400–700)
            return round({"mid": 2600, "hub": 1500}.get(r.get("motor"), 2000) * max(tier, 0.55) * 0.7)
        if r.get("vintage"):
            return 600
        n = {"oma": 650, "city": 700, "hybrid": 850, "race": 1300, "gravel": 1500, "mtb": 900}.get(typ, 700) * tier
        g = r.get("gears")
        if typ in ("oma", "city") and (g is None or (g is not True and g == 1)):
            n *= 0.8
        if typ in ("race", "gravel", "mtb", "hybrid"):
            n *= (1.25 if r.get("groupset") else 1.0) * (1.5 if r.get("carbon") else 1.0)
        return round(n)

    def usable_ref(self, r):
        p = r.get("price")
        return bool(p and p >= 10 and (r.get("ptype") or "") not in ("SEE_DESCRIPTION", "RESERVED")
                    and not r.get("damage") and self.prefilter({}, r, True))

    # ---------------------------------------------------------------- push layout
    def facts(self, r):
        a = r.get("ai") or {}

        def g(f):
            return a.get(f) if a.get(f) not in (None, "") else r.get(f)
        return {"brand": r.get("brand") or "", "type": g("type") or "city", "electric": g("electric"),
                "frame_cm": g("frame_cm"), "frame_s": r.get("frame_s") or (f"{a['frame_cm']:g} cm" if a.get("frame_cm") else ""),
                "gears": g("gears"), "wheel": g("wheel_inch"), "year": g("year"), "groupset": r.get("groupset"),
                "carbon": r.get("carbon"), "motor": r.get("motor"), "tier": r.get("tier"), "guess": False}

    def headline_bits(self, f, r):
        typ = ("e-bike" if f["electric"] else TYPE_EN.get(f["type"], "bike"))
        g = f["gears"]
        return [(f["brand"] or "Bike", 0), (typ, 0), (f"{g}sp" if isinstance(g, int) and g > 1 else "", 2),
                (f["frame_s"].replace(" cm", "cm") if f["frame_s"] else "", 1)]

    def spec_bits(self, f, r):
        g = f["gears"]
        gears = "gears" if g is True else "single speed" if g == 1 else f"{g} gears" if g else "gears ?"
        return [("e-bike " if f["electric"] else "") + TYPE_EN.get(f["type"], "bike"),
                f"frame {f['frame_s']}" if f["frame_s"] else "frame ?", gears,
                f"{f['wheel']:g}\"" if f["wheel"] else "", f["groupset"] or "", "carbon" if f["carbon"] else "",
                {"mid": "mid motor", "hub": "hub motor"}.get(f["motor"], ""), str(f["year"] or "")]

    def quality_dot(self, f, r):
        """Top brand +2 (mid +1), gears (≥3) +1, good groupset / carbon / mid motor +1 → 🟢 ≥3, 🟠 2, 🔴 ≤1."""
        g = f["gears"]
        pts = {"top": 2, "mid": 1}.get(f["tier"], 0) + (g is True or (isinstance(g, int) and g >= 3)) + \
            bool(f["groupset"] or f["carbon"] or f["motor"] == "mid")
        return GREEN if pts >= 3 else ORANGE if pts >= 2 else RED

    def notes(self, r):
        out = []
        if r.get("no_key"):
            out.append("🚩 No key/lock mentioned: ask for the receipt")
        if r.get("electric"):
            dead = "battery dead / missing" in (r.get("damage") or "") or \
                re.search(r"batter|accu", (r.get("ai") or {}).get("defects") or "", re.I)
            out.append("🔋 Battery dead or missing: a new one costs €400–700" if dead
                       else "🔋 Ask battery age and range (new €400–700)")
        if RISKY.search(r.get("brand") or "") and r.get("electric"):
            out.append("🚩 VanMoof/Cowboy: check it unlocks and the app works")
        return out

    def summary_cols(self, r):
        return [("Tipo", ("e-" if r.get("electric") else "") + TYPE_EN.get(r.get("type"), "?")),
                ("Cuadro", r.get("frame_s") or "?")]

    def sample(self):
        return self.parse({"title": "Gazelle Chamonix damesfiets 7 versnellingen", "price": 95, "ptype": "FIXED", "cat": 447,
                "attrs": {"brand": "Gazelle", "frameHeight": "53 tot 57 cm"}, "city": "Amsterdam", "km": 2.1,
                "desc": "Nette fiets, achterband lek, verder prima.", "id": "sample"})

    def ai_apply_extra(self, r, a):
        if a.get("frame_cm") and not r.get("frame_s"):
            r["frame_s"] = f"{a['frame_cm']:g} cm"
        return r
