#!/usr/bin/env python3
"""Deterministic wine label metadata parser combining Drive taxonomy and Vision OCR."""

import hashlib
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST_PATH = ROOT / "scripts" / "archive_source" / "list"
OCR_RAW_PATH = ROOT / "data" / "ocr_raw.jsonl"
OUT_PATH = ROOT / "data" / "metadata_baseline.jsonl"

# Patterns to ignore when looking for vintage years (founding dates, bicentennials, etc.)
HISTORICAL_PREFIX_RE = re.compile(
    r"(?:fond[ée]e?\s+en|depuis|established|est\.?|seit|since|anno|bicentenaire|tradition|maison\s+fond[ée]e|-\s*1[0-8]\d{2}\s*-|©)\s*$",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(19\d{2}|200\d|201[0-5])\b")
POSTAL_5_RE = re.compile(r"\b(\d{5})\s+([A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’\- ]{2,30})\b")
ABV_RE = re.compile(r"\b(\d{1,2}(?:[.,]\d{1,2})?)\s*(?:%\s*(?:vol\.?|alc\.?)|°(?:\s*(?:gl|vol))?)\b", re.IGNORECASE)
VOL_RE = re.compile(r"\b(\d+(?:[.,]\d+)?)\s*(cl|ml|l)\b", re.IGNORECASE)

PRODUCER_KEYWORDS = [
    r"\bch[âa]teau\b",
    r"\bdomaine\b",
    r"\bmaison\b",
    r"\bclos\b",
    r"\bcave\b",
    r"\bmas\b",
    r"\babbaye\b",
    r"\bmarquis[e]?\b",
    r"\bcomte\b",
    r"\bbaron\b",
    r"\bveuve\b",
    r"\bfamille\b",
    r"\bcoop[ée]rative\b",
    r"\bvignerons?\b",
    r"\bproducteurs?\b",
    r"\bhéritiers\b",
    r"\bweingut\b",
    r"\bwinzer\b",
    r"\bkellerei\b",
    r"\bcantina\b",
    r"\btenuta\b",
    r"\bfattoria\b",
    r"\bazienda\b",
    r"\bbodega[s]?\b",
    r"\bquinta\b",
    r"\bcellar[s]?\b",
    r"\bwinery\b",
    r"\bestate\b",
    r"\bvineyard[s]?\b",
]
PRODUCER_RE = re.compile("|".join(PRODUCER_KEYWORDS), re.IGNORECASE)

AOC_RE = re.compile(
    r"(appellation\s+[A-Za-zÀ-ÖØ-öø-ÿ0-9'’\- ]{2,45}?\s+(?:contr[ôo]l[ée]e|prot[ée]g[ée]e)|vin\s+d[ée]limit[ée]\s+de\s+qualit[ée]\s+sup[ée]rieure|v\.?d\.?q\.?s\.?|vin\s+de\s+pays\s+[A-Za-zÀ-ÖØ-öø-ÿ'’\- ]{2,40}|denominazione\s+di\s+origine\s+(?:controllata(?:\s+e\s+garantita)?)|d\.?o\.?c\.?g?\.?|denominaci[óo]n\s+de\s+origen(?:\s+calificada)?|qualit[äa]tswein(?:\s+mit\s+pr[äa]dikat)?)",
    re.IGNORECASE,
)

CLASSIFICATION_PATTERNS = [
    ("Grand Cru Classé", re.compile(r"\bgrand\s+cru\s+class[ée]\b", re.I)),
    ("Premier Grand Cru Classé", re.compile(r"\b(?:1er|premier)\s+grand\s+cru\s+class[ée]\b", re.I)),
    ("Premier Cru", re.compile(r"\b(?:1er|premier)\s+cru\b", re.I)),
    ("Grand Cru", re.compile(r"\bgrand\s+cru\b", re.I)),
    ("Cru Bourgeois", re.compile(r"\bcru\s+bourgeois\b", re.I)),
    ("Cru Artisan", re.compile(r"\bcru\s+artisan\b", re.I)),
    ("Cru Classé", re.compile(r"\bcru\s+class[ée]\b", re.I)),
    ("Millésimé", re.compile(r"\bmill[ée]sim[ée]e?\b", re.I)),
    ("Blanc de Blancs", re.compile(r"\bblanc\s+de\s+blancs\b", re.I)),
    ("Blanc de Noirs", re.compile(r"\bblanc\s+de\s+noirs\b", re.I)),
    ("Brut Nature", re.compile(r"\bbrut\s+(?:nature|z[ée]ro|sauvage)\b", re.I)),
    ("Extra Brut", re.compile(r"\bextra\s+brut\b", re.I)),
    ("Brut", re.compile(r"\bbrut\b", re.I)),
    ("Demi-Sec", re.compile(r"\bdemi[- ]sec\b", re.I)),
    ("Extra Dry", re.compile(r"\bextra\s+dry\b", re.I)),
    ("Vieilles Vignes", re.compile(r"\bvieilles?\s+vignes?\b", re.I)),
    ("Sur Lie", re.compile(r"\bsur\s+lie\b", re.I)),
    ("Vendanges Tardives", re.compile(r"\bvendanges?\s+tardives?\b", re.I)),
    ("Sélection de Grains Nobles", re.compile(r"\bs[ée]lection\s+de\s+grains?\s+nobles?\b", re.I)),
    ("Grande Réserve", re.compile(r"\bgrande\s+r[ée]serve\b", re.I)),
    ("Réserve", re.compile(r"\br[ée]serve\b", re.I)),
    ("Cuvée Spéciale", re.compile(r"\bcuv[ée]e\s+sp[ée]ciale\b", re.I)),
    ("Supérieur", re.compile(r"\bsup[ée]rieur[e]?\b", re.I)),
    ("Villages", re.compile(r"\bvillages\b", re.I)),
    ("Gran Reserva", re.compile(r"\bgran\s+reserva\b", re.I)),
    ("Reserva", re.compile(r"\breserva\b", re.I)),
    ("Riserva", re.compile(r"\briserva\b", re.I)),
    ("Crianza", re.compile(r"\bcrianza\b", re.I)),
    ("Classico", re.compile(r"\bclassico\b", re.I)),
    ("Spätlese", re.compile(r"\bsp[äa]tlese\b", re.I)),
    ("Auslese", re.compile(r"\bauslese\b", re.I)),
    ("Kabinett", re.compile(r"\bkabinett\b", re.I)),
    ("Tawny", re.compile(r"\btawny\b", re.I)),
    ("Ruby", re.compile(r"\bruby\b", re.I)),
    ("LBV", re.compile(r"\b(?:late\s+bottled\s+vintage|lbv)\b", re.I)),
    ("Single Malt", re.compile(r"\bsingle\s+malt\b", re.I)),
    ("VSOP", re.compile(r"\bv\.?s\.?o\.?p\.?\b", re.I)),
    ("XO", re.compile(r"\bx\.?o\.?\b", re.I)),
]

GRAPE_PATTERNS = [
    ("Cabernet Sauvignon", re.compile(r"\bcabernet[- ]sauvignon\b", re.I)),
    ("Cabernet Franc", re.compile(r"\bcabernet[- ]franc\b", re.I)),
    ("Merlot", re.compile(r"\bmerlot\b", re.I)),
    ("Pinot Noir", re.compile(r"\bpinot\s+noir\b", re.I)),
    ("Pinot Gris", re.compile(r"\b(?:pinot\s+gris|tokay\s+pinot\s+gris)\b", re.I)),
    ("Pinot Blanc", re.compile(r"\bpinot\s+blanc\b", re.I)),
    ("Pinot Meunier", re.compile(r"\bpinot\s+meunier\b", re.I)),
    ("Chardonnay", re.compile(r"\bchardonnay\b", re.I)),
    ("Sauvignon Blanc", re.compile(r"\bsauvignon(?:\s+blanc)?\b", re.I)),
    ("Riesling", re.compile(r"\briesling\b", re.I)),
    ("Gewurztraminer", re.compile(r"\bgew[uü]rztraminer\b", re.I)),
    ("Sylvaner", re.compile(r"\bsylvaner\b", re.I)),
    ("Muscat", re.compile(r"\bmuscat\b", re.I)),
    ("Syrah", re.compile(r"\b(?:syrah|shiraz)\b", re.I)),
    ("Grenache", re.compile(r"\bgrenache\b", re.I)),
    ("Gamay", re.compile(r"\bgamay\b", re.I)),
    ("Chenin Blanc", re.compile(r"\bchenin(?:\s+blanc)?\b", re.I)),
    ("Malbec", re.compile(r"\b(?:malbec|auxerrois|c[ôo]t)\b", re.I)),
    ("Mourvèdre", re.compile(r"\bmourv[èe]dre\b", re.I)),
    ("Carignan", re.compile(r"\bcarignan\b", re.I)),
    ("Cinsault", re.compile(r"\bcinsault\b", re.I)),
    ("Viognier", re.compile(r"\bviognier\b", re.I)),
    ("Chasselas", re.compile(r"\b(?:chasselas|fendant)\b", re.I)),
    ("Savagnin", re.compile(r"\bsavagnin\b", re.I)),
    ("Tempranillo", re.compile(r"\btempranillo\b", re.I)),
    ("Sangiovese", re.compile(r"\bsangiovese\b", re.I)),
    ("Nebbiolo", re.compile(r"\bnebbiolo\b", re.I)),
    ("Barbera", re.compile(r"\bbarbera\b", re.I)),
    ("Zinfandel", re.compile(r"\bzinfandel\b", re.I)),
    ("Sémillon", re.compile(r"\bs[ée]millon\b", re.I)),
    ("Melon de Bourgogne", re.compile(r"\bmelon\s+de\s+bourgogne\b", re.I)),
    ("Aligoté", re.compile(r"\baligot[ée]\b", re.I)),
]

AWARD_PATTERNS = [
    ("Médaille d'Or", re.compile(r"m[ée]daille\s+d['’ ]?or", re.I)),
    ("Médaille d'Argent", re.compile(r"m[ée]daille\s+d['’ ]?argent", re.I)),
    ("Médaille de Bronze", re.compile(r"m[ée]daille\s+de\s+bronze", re.I)),
    ("Concours Général Agricole", re.compile(r"concours\s+g[ée]n[ée]ral\s+agricole|paris\s+19\d{2}|paris\s+20\d{2}", re.I)),
    ("Concours de Mâcon", re.compile(r"concours\s+(?:des\s+grands\s+vins\s+)?(?:de\s+)?m[âa]con", re.I)),
    ("Tastevinage", re.compile(r"tastevin[ée]e?|confr[ée]rie\s+des\s+chevaliers\s+du\s+tastevin", re.I)),
    ("Coup de Cœur", re.compile(r"coup\s+de\s+c[oœ]ur|guide\s+hachette", re.I)),
]

# Known wine style mappings by appellation keywords (case-insensitive)
ROSE_APPELLATIONS = {
    "tavel", "rosé d'anjou", "rose d'anjou", "cabernet d'anjou", "côtes de provence", "cotes de provence",
    "coteaux d'aix", "coteaux varois", "bandol rosé", "languedoc rosé", "listel", "gris de gris",
    "marsannay rosé", "lirac rosé", "sancerre rosé", "chinon rosé", "rosé des riceys",
}
RED_APPELLATIONS = {
    "brouilly", "morgon", "fleurie", "moulin-à-vent", "moulin à vent", "juliénas", "chénas", "chiroubles",
    "régnié", "saint-amour", "côte de brouilly", "beaujolais", "saint-émilion", "pomerol", "lalande de pomerol",
    "pauillac", "margaux", "saint-estèphe", "saint-julien", "listrac", "moulis", "haut-médoc", "médoc",
    "côtes de bourg", "fronsac", "canon fronsac", "côtes de castillon", "pessac-léognan", "graves",
    "premières côtes de blaye", "blaye", "bordeaux supérieur", "chinon", "bourgueil", "saint-nicolas-de-bourgueil",
    "saumur-champigny", "saumur - champigny", "cahors", "madiran", "bandol", "châteauneuf-du-pape",
    "gigondas", "vacqueyras", "cornas", "côte-rôtie", "hermitage", "crozes-hermitage", "saint-joseph",
    "côtes du rhône", "côtes-du-rhône", "côtes du ventoux", "ventoux", "côtes du luberon", "costières de nîmes",
    "gevrey-chambertin", "pommard", "volnay", "nuits-saint-georges", "chambolle-musigny", "vosne-romanée",
    "aloxe-corton", "beaune", "savigny", "mercurey", "givry", "maranges", "santenay", "morey-saint-denis",
    "clos de vougeot", "bourgogne passe-tout-grains", "hautes côtes de nuits", "hautes côtes de beaune",
    "barolo", "barbaresco", "chianti", "brunello", "valpolicella", "lambrusco", "bardolino", "sangiovese",
    "rioja", "ribera del duero", "toro", "priorat", "fitou", "minervois", "corbières", "faugères",
    "saint-chinian", "pic saint loup", "côtes du roussillon", "collioure", "irouléguy", "buzet", "fronton",
    "gaillac", "marcillac", "arbois", "trousseau", "poulsard", "patrimonio", "ajaccio", "dôle", "pinot noir",
}
WHITE_APPELLATIONS = {
    "muscadet", "chablis", "petit chablis", "sancerre", "pouilly-fumé", "pouilly fumé", "vouvray", "montlouis",
    "savennières", "meursault", "puligny-montrachet", "chassagne-montrachet", "pouilly-fuissé", "mâcon-villages",
    "mâcon villages", "saint-véran", "viré-clessé", "montagny", "rully", "pernand-vergelesses", "aligoté",
    "riesling", "gewurztraminer", "sylvaner", "pinot blanc", "pinot gris", "tokay", "edelzwicker", "klevener",
    "entre-deux-mers", "condrieu", "château-grillet", "cassis", "quincy", "reuilly", "menetou-salon",
    "chasselas", "fendant", "dézaley", "epesses", "saint-saphorin", "yvorne", "aigle", "johannisberg",
    "vin jaune", "château-chalon", "l'étoile", "soave", "pinot grigio", "gavi", "frascati", "orvieto",
    "verdicchio", "trebbiano", "mosel", "rheingau", "rheinhessen", "baden", "franken", "nahe", "pfalz",
    "württemberg", "grüner veltliner", "chardonnay", "sauvignon", "viognier", "pacherenc", "gros-plant",
}
SWEET_APPELLATIONS = {
    "sauternes", "barsac", "monbazillac", "loupiac", "sainte-croix-du-mont", "cérons", "cadillac",
    "coteaux du layon", "quarts de chaume", "bonnezeaux", "coteaux de l'aubance", "jurançon",
    "muscat de rivesaltes", "muscat de beaumes-de-venise", "banyuls", "maury", "rivesaltes",
    "vendanges tardives", "tokaj", "eiswein", "beerenauslese", "trockenbeerenauslese",
}
SPARKLING_APPELLATIONS = {
    "champagne", "crémant", "mousseux", "blanquette de limoux", "clairette de die", "saumur brut",
    "vouvray brut", "cava", "prosecco", "asti", "franciacorta", "sekt", "sparkling", "spumante",
}
FORTIFIED_APPELLATIONS = {
    "porto", "port", "madère", "madeira", "xérès", "sherry", "jerez", "marsala", "pineau des charentes",
    "floc de gascogne", "macvin", "malaga", "moscatel",
}

LOWER_PARTICLES = {"de", "du", "des", "la", "le", "les", "et", "au", "aux", "à", "sur", "en", "par", "di", "da", "del", "della", "von", "zu"}
GENERIC_MARKETING_RE = re.compile(
    r"^(?:grand\s+vin(?:\s+de\s+[A-Za-zÀ-ÖØ-öø-ÿ\- ]+)?|vin\s+fin(?:\s+de\s+[A-Za-zÀ-ÖØ-öø-ÿ\- ]+)?|"
    r"product\s+of\s+\w+|produce\s+of\s+\w+|produit\s+de\s+\w+|"
    r"bordeaux|bourgogne|champagne|alsace|c[ôo]tes[- ]du[- ]rh[ôo]ne|beaujolais|muscadet|sancerre|chinon|"
    r"appellation\s+.*|mis\s+en\s+bouteille.*|r[ée]colte\s+\d+|"
    r"propri[ée]taire.*|r[ée]coltant.*|n[ée]gociant.*|contient\s+des\s+sulfites)$",
    re.IGNORECASE,
)

FOLDER_GRAPE_HINTS = [
    ("Gewurztraminer", re.compile(r"gewurztraminer", re.I)),
    ("Riesling", re.compile(r"\briesling\b", re.I)),
    ("Sylvaner", re.compile(r"\bsylvaner\b", re.I)),
    ("Pinot Noir", re.compile(r"pinot\s+noir", re.I)),
    ("Pinot Gris", re.compile(r"pinot\s+gris", re.I)),
    ("Pinot Blanc", re.compile(r"pinot\s+blanc", re.I)),
    ("Muscat", re.compile(r"\bmuscat\b", re.I)),
    ("Chardonnay", re.compile(r"\b(?:chablis|petit chablis|meursault|puligny|chassagne|pouilly-fuiss[ée]|m[âa]con)\b", re.I)),
    ("Sauvignon Blanc", re.compile(r"\b(?:sancerre|pouilly[- ]fum[ée]|quincy|reuilly|menetou-salon)\b", re.I)),
    ("Melon de Bourgogne", re.compile(r"\bmuscadet\b", re.I)),
    ("Gamay", re.compile(r"\b(?:brouilly|morgon|fleurie|moulin[- ]à[- ]vent|juliénas|chénas|chiroubles|régnié|saint-amour|beaujolais)\b", re.I)),
    ("Malbec", re.compile(r"\bcahors\b", re.I)),
    ("Cabernet Franc", re.compile(r"\b(?:chinon|bourgueil|saint-nicolas-de-bourgueil|saumur\s*-\s*champigny)\b", re.I)),
    ("Chenin Blanc", re.compile(r"\b(?:vouvray|montlouis|savennières|coteaux du layon|quarts de chaume|bonnezeaux)\b", re.I)),
    ("Chasselas", re.compile(r"\b(?:fendant|dézaley|epesses|saint-saphorin|yvorne)\b", re.I)),
]


def normalize_scan_date(filename: str):
    m = re.match(r"^(\d{4})_(\d{2})_(\d{2})_", filename)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return None


def detect_category(folder_nfc: str) -> str:
    low = folder_nfc.lower()
    if any(k in low for k in ["whisky", "liqueur", "apéritif", "digestif", "vodka", "cognac", "armagnac", "calvados", "rhum", "eau de vie", "marc", "bourbon", "gin", "tequila", "pastis"]):
        return "spirits"
    if any(k in low for k in ["cidre", "poiré", "chouchen", "hydromel", "vins de fruits"]):
        return "cider_other"
    if any(k in low for k in ["porto", "madère", "xérès", "pineau", "floc", "banyuls", "maury", "rivesaltes"]):
        return "fortified"
    if any(k in low for k in ["champagne", "mousseux", "crémant", "blanquette", "clairette de die"]):
        return "sparkling"
    return "wine"


def extract_vintage(lines, filename):
    # Check filename first (Suresnes 1980 / 1982)
    m_fn = re.search(r"\b(19\d{2}|200\d|201[0-5])\b", filename)
    if m_fn:
        return int(m_fn.group(1))

    candidates = []
    for idx, line in enumerate(lines):
        text = line["t"]
        for m in YEAR_RE.finditer(text):
            year = int(m.group(1))
            prefix = text[: m.start()]
            suffix = text[m.end() :]
            # Skip historical founding years / copyright / postal codes / phones
            if HISTORICAL_PREFIX_RE.search(prefix):
                continue
            if re.match(r"^\s*[A-ZÀ-ÖØ-Þ]{2,}", suffix) and re.search(r"(?:^|\s)\d{5}\b", text):
                # Likely a 5-digit postal code if merged weirdly
                continue
            if re.search(r"depuis|fond[ée]|tradition|si[èe]cle|©|copyright|bicentenaire", text, re.I):
                # Allow if it's e.g. "1986" on a ribbon separate from "Bicentenaire 1988"
                if "©" in text or "fond" in text.lower() or "depuis" in text.lower():
                    continue
            # Prefer years standing alone or on prominent lines, and 1950-2013
            score = 0
            if text.strip() == str(year):
                score += 5
            if 1950 <= year <= 2013:
                score += 3
            elif 1920 <= year < 1950:
                score += 1
            else:
                score -= 2
            score += line.get("h", 0.0) * 40.0
            candidates.append((score, year))

    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


def normalize_producer_case(text: str) -> str:
    """Clean ALL-CAPS OCR producer strings into readable French/European Title Case."""
    s = re.sub(r"\s+", " ", text).strip(" -·•|")
    if not s:
        return ""
    letters = [c for c in s if c.isalpha()]
    upper_ratio = sum(1 for c in letters if c.isupper()) / len(letters) if letters else 0.0
    if upper_ratio >= 0.72:
        words = s.split(" ")
        fixed = []
        for idx, w in enumerate(words):
            lw = w.lower()
            if idx > 0 and lw in LOWER_PARTICLES:
                fixed.append(lw)
            elif "'" in w or "’" in w:
                sep = "'" if "'" in w else "’"
                p1, p2 = w.split(sep, 1)
                p1_norm = p1.lower() if (idx > 0 and p1.lower() in {"d", "l"}) else p1.capitalize()
                fixed.append(f"{p1_norm}{sep}{p2.capitalize()}")
            elif "-" in w:
                fixed.append("-".join(part.lower() if (j > 0 and part.lower() in LOWER_PARTICLES) else part.capitalize() for j, part in enumerate(w.split("-"))))
            else:
                fixed.append(w.capitalize())
        s = " ".join(fixed)
    s = re.sub(r"\bChateau\b", "Château", s)
    s = re.sub(r"\bCote\b", "Côte", s)
    s = re.sub(r"\bCotes\b", "Côtes", s)
    s = re.sub(r"\bSt[- ]", "Saint-", s)
    return s


def extract_producer(lines):
    if not lines:
        return None
    scored = []
    fallback = []
    for line in lines:
        t = line["t"].strip()
        if len(t) < 3 or len(t) > 75:
            continue
        if re.match(r"^[\d\s.,%°clmL/]+$", t):
            continue
        if re.search(r"mis en bouteille|appellation|produit de france|produce of france|propri[ée]taire|r[ée]coltant|n[ée]gociant|contient des sulfites", t, re.I):
            continue
        score = line.get("h", 0.02) * 100.0
        if PRODUCER_RE.search(t):
            score += 7.5
        if 0.15 <= line.get("y", 0.5) <= 0.72:
            score += 1.5
        if GENERIC_MARKETING_RE.match(t):
            fallback.append((score - 8.0, t))
        else:
            scored.append((score, t))
    pool = scored if scored else fallback
    if not pool:
        return None
    pool.sort(key=lambda x: x[0], reverse=True)
    return normalize_producer_case(pool[0][1])


def extract_appellation(lines, folder_parts):
    full_text = "\n".join(l["t"] for l in lines)
    m = AOC_RE.search(full_text)
    if m:
        app = re.sub(r"\s+", " ", m.group(1)).strip()
        return app
    # Fall back to deepest meaningful folder segment
    if len(folder_parts) >= 3:
        return folder_parts[-1]
    if len(folder_parts) == 2:
        return folder_parts[1]
    return folder_parts[0] if folder_parts else None


def extract_style(lines, folder_nfc, category):
    if category == "spirits":
        return "spirit"
    if category == "fortified":
        return "fortified"
    if category == "cider_other":
        return "cider"
    if category == "sparkling":
        return "sparkling"

    full_low = (" ".join(l["t"] for l in lines) + " " + folder_nfc).lower()
    if any(k in full_low for k in ROSE_APPELLATIONS) or re.search(r"\b(vin\s+ros[ée]|ros[ée])\b", full_low):
        return "rose"
    if any(k in full_low for k in SPARKLING_APPELLATIONS):
        return "sparkling"
    if any(k in full_low for k in FORTIFIED_APPELLATIONS):
        return "fortified"
    if any(k in full_low for k in SWEET_APPELLATIONS) or re.search(r"\b(moelleux|liquoreux|doux|vendanges tardives|grains nobles)\b", full_low):
        return "sweet"
    if re.search(r"\b(vin rouge|rouge|red wine|tinto|rosso|rotwein)\b", full_low):
        return "red"
    if re.search(r"\b(vin blanc|blanc|white wine|blanco|bianco|weisswein|weißwein)\b", full_low):
        return "white"
    for ap in RED_APPELLATIONS:
        if ap in full_low:
            return "red"
    for ap in WHITE_APPELLATIONS:
        if ap in full_low:
            return "white"
    return "unknown"


def extract_note(full_text: str):
    low = full_text.lower()
    if "bicentenaire" in low and ("révolution" in low or "revolution" in low):
        if "folon" in low:
            return "Official French Revolution Bicentennial label with artwork by Jean-Michel Folon."
        return "Commemorative French Revolution Bicentennial edition."
    if "hospices de beaune" in low:
        return "Historic Hospices de Beaune charity auction cuvée."
    m = re.search(r"(?:maison\s+fond[ée]e|fond[ée]e?)\s+en\s+(1[4-8]\d{2})", low)
    if m:
        return f"Historic estate/house founded in {m.group(1)}."
    if "centenaire" in low:
        return "Commemorative centennial edition label."
    return None


def extract_bottling(full_text):
    low = full_text.lower()
    if re.search(r"mis en bouteille[s]? au ch[âa]teau", low):
        return "Mis en bouteille au Château"
    if re.search(r"mis en bouteille[s]? au domaine", low):
        return "Mis en bouteille au Domaine"
    if re.search(r"mis en bouteille[s]? [àa] la propri[ée]t[ée]", low):
        return "Mis en bouteille à la Propriété"
    if re.search(r"mis en bouteille[s]? dans la r[ée]gion de production", low):
        return "Région de Production"
    if re.search(r"coop[ée]rative|cave coop", low):
        return "Coopérative"
    if re.search(r"n[ée]gociant|[ée]leveur", low):
        return "Négociant"
    return None


def extract_commune(lines):
    for line in lines:
        t = line["t"]
        m = POSTAL_5_RE.search(t)
        if m:
            code, city = m.group(1), m.group(2).strip(" -/,.")
            # Filter out invalid postal codes like 00000
            if not code.startswith("00"):
                return f"{city.title()} ({code})"
        m2 = re.search(r"propri[ée]taire\s+[àa]\s+([A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ'’\- ]+(?:\([^)]+\))?)", t, re.I)
        if m2:
            return m2.group(1).strip(" .,")
    return None


def main():
    raw_lines = [line.strip().strip('"') for line in LIST_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    ocr_by_id = {}
    with OCR_RAW_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            obj = json.loads(line)
            ocr_by_id[obj["id"]] = obj

    stats = {
        "total": 0,
        "has_ocr": 0,
        "has_producer": 0,
        "has_vintage": 0,
        "has_appellation": 0,
        "has_classification": 0,
        "has_grapes": 0,
        "has_abv": 0,
        "has_vol": 0,
        "has_commune": 0,
        "has_bottling": 0,
        "has_awards": 0,
        "has_style": 0,
    }

    with OUT_PATH.open("w", encoding="utf-8") as out_fh:
        for raw_path in raw_lines:
            h = hashlib.md5(raw_path.encode("utf-8")).hexdigest()
            nfc_path = unicodedata.normalize("NFC", raw_path)
            parts = nfc_path.split("/")
            # parts[0] == "Monde"
            folder_parts = parts[1:-1]
            folder_nfc = "/".join(folder_parts)
            filename = parts[-1]

            ocr = ocr_by_id.get(h, {"w": 0, "h": 0, "colors": ["#E8DFD1"], "lines": []})
            lines = ocr.get("lines", [])
            full_text = "\n".join(l["t"] for l in lines)

            category = detect_category(folder_nfc)
            vintage = extract_vintage(lines, filename)
            producer = extract_producer(lines)
            appellation = extract_appellation(lines, folder_parts)
            style = extract_style(lines, folder_nfc, category)

            classifications = [name for name, pat in CLASSIFICATION_PATTERNS if pat.search(full_text)]
            grapes = [name for name, pat in GRAPE_PATTERNS if pat.search(full_text)]
            for gname, gpat in FOLDER_GRAPE_HINTS:
                if gname not in grapes and (gpat.search(folder_nfc) or (appellation and gpat.search(appellation))):
                    grapes.append(gname)
            awards = [name for name, pat in AWARD_PATTERNS if pat.search(full_text)]
            note = extract_note(full_text)

            m_abv = ABV_RE.search(full_text)
            abv = m_abv.group(1).replace(",", ".") + "%" if m_abv else None

            m_vol = VOL_RE.search(full_text)
            vol = None
            if m_vol:
                num = m_vol.group(1).replace(",", ".")
                unit = m_vol.group(2).lower()
                vol = f"{num} {unit}"

            commune = extract_commune(lines)
            bottling = extract_bottling(full_text)
            scan_date = normalize_scan_date(filename)

            rec = {
                "id": h,
                "raw_path": raw_path,
                "folder_path": folder_nfc,
                "continent": folder_parts[0] if len(folder_parts) > 0 else None,
                "country": folder_parts[1] if len(folder_parts) > 1 else folder_parts[0],
                "region": folder_parts[2] if len(folder_parts) > 2 else None,
                "subregion": folder_parts[3] if len(folder_parts) > 3 else None,
                "appellation_folder": folder_parts[-1] if folder_parts else None,
                "category": category,
                "scan_date": scan_date,
                "w": ocr.get("w", 0),
                "h": ocr.get("h", 0),
                "colors": ocr.get("colors", ["#E8DFD1"]),
                "producer": producer,
                "vintage": vintage,
                "appellation": appellation,
                "classification": classifications,
                "style": style,
                "grapes": grapes,
                "abv": abv,
                "volume": vol,
                "commune": commune,
                "bottling": bottling,
                "awards": awards,
                "note": note,
                "ocr_lines": lines,
                "ocr_text": full_text,
            }
            out_fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

            stats["total"] += 1
            if lines:
                stats["has_ocr"] += 1
            if producer:
                stats["has_producer"] += 1
            if vintage:
                stats["has_vintage"] += 1
            if appellation:
                stats["has_appellation"] += 1
            if classifications:
                stats["has_classification"] += 1
            if grapes:
                stats["has_grapes"] += 1
            if abv:
                stats["has_abv"] += 1
            if vol:
                stats["has_vol"] += 1
            if commune:
                stats["has_commune"] += 1
            if bottling:
                stats["has_bottling"] += 1
            if awards:
                stats["has_awards"] += 1
            if style and style != "unknown":
                stats["has_style"] += 1

    print("Baseline metadata extraction complete:")
    for k, v in stats.items():
        pct = (v / stats["total"] * 100.0) if stats["total"] else 0.0
        print(f"  {k:20s}: {v:5d} ({pct:.1f}%)")


if __name__ == "__main__":
    main()
