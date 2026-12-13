import argparse
from collections import Counter, defaultdict
import csv
import html
import json
import math
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from scene_schema import V2_OPTIONAL_COLUMNS, normalize_scene_row  # noqa: E402

EXPLAINER_SFX = {
    "none", "off", "pop", "whoosh", "click", "chime", "thud", "impact_hit",
    "paper_flip", "pen_scribble", "stamp", "clock_tick", "glitch",
    "record_scratch", "tension_riser", "cash_register", "heartbeat",
}
LEGACY_SFX = {
    "rain_loop", "wind_loop", "hiss", "spark", "wood_snap", "fire_whoosh", "footsteps",
}
VALID_SFX = EXPLAINER_SFX | LEGACY_SFX
VALID_CAMERA = {"zoom_in", "zoom_out", "pan_lr", "pan_rl", "static_punch", "static"}
VALID_VISUAL_TYPES = {"grid", "scene", "motion"}
STATIC_VISUAL_TYPES = {"grid", "scene"}
RATE_RE = re.compile(r"^[+-]\d+%$")
GRID_SIZE = 4
PANEL_POSITIONS = ("Top-Left", "Top-Right", "Bottom-Left", "Bottom-Right")

POLICY_BLOCKLIST = [
    "naked", "nude", "unclothed", "bare", "shirtless", "topless", "underwear", "bathing",
    "blood", "bleed", "bleeding", "bloody", "gore", "gory", "wound", "wounded", "injury",
    "flesh", "corpse", "dead body", "kill", "killing", "murder", "stab", "shoot", "shooting",
    "gun", "pistol", "rifle", "weapon", "torture", "suicide", "hang", "drown", "drowning",
    "choke", "severed", "burn victim", "violent", "violence", "bruise", "scar",
]
POLICY_PATTERNS = [
    (term, re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE))
    for term in POLICY_BLOCKLIST
]
SAFETY_FOOTER = (
    "Safety: Clean family-friendly PG educational 2D vector illustration, "
    "all characters fully clothed, zero nudity, zero blood, zero gore, no text or watermarks."
)
SAFETY_FOOTER_RE = re.compile(
    r"\bSafety:\s*Clean\s+family-friendly\s+PG\s+educational\s+2D\s+vector\s+illustration,\s*"
    r"all\s+characters\s+fully\s+clothed,\s*zero\s+nudity,\s*zero\s+blood,\s*zero\s+gore,\s*"
    r"no\s+text\s+or\s+watermarks\.?",
    re.IGNORECASE,
)
REF_PROMPT_FIELDS = ("reference_sheet_prompt", "character_ref_prompt", "character_sheet_prompt")
GLOBAL_CAST_PATH = Path(__file__).resolve().parent.parent / "config" / "character_cast.json"
FACTS_BANK_PATH = Path(__file__).resolve().parent.parent / "config" / "facts_bank.json"
FACTS_BANK_MIN_ENTRIES = 20
FACTS_BANK_REQUIRED_KEYS = (
    "id",
    "topic",
    "mechanism",
    "source_or_basis",
    "everyday_moment",
    "concrete_math_or_truth",
    "practical_fix",
    "long_form_angle",
    "short_reels_hook",
    "used_in",
)
EP06_OUTRO_WINDOW_SCENES = 5
EP06_OUTRO_CLICHE_PATTERNS = [
    ("in conclusion", re.compile(r"\bin\s+conclusion\b", re.IGNORECASE)),
    ("to summarize", re.compile(r"\bto\s+summarize\b", re.IGNORECASE)),
    ("thanks for watching", re.compile(r"\bthank(?:s|\s+you)\s+for\s+watching\b", re.IGNORECASE)),
]
EP06_CHECKLIST_LINE_RE = re.compile(r"^\s*[-*]\s*\[[ xX]\]")
EP06_AFFILIATE_TRIGGER_PATTERNS = [
    ("amzn.to", re.compile(r"\bamzn\.to\b", re.IGNORECASE)),
    ("amazon.", re.compile(r"\bamazon\.[a-z]{2,}\b", re.IGNORECASE)),
    ("?ref=", re.compile(r"[?&]ref=", re.IGNORECASE)),
    ("utm_", re.compile(r"(?:[?&]|\b)utm_", re.IGNORECASE)),
    ("affiliate", re.compile(r"\baffiliate\b", re.IGNORECASE)),
]
EP06_FTC_DISCLOSURE_LINE_RE = re.compile(
    r"(?:"
    r"\b(?:ftc\s+|affiliate\s+)?disclosure\s*:"
    r"|\bftc\s+disclosure\b"
    r"|\baffiliate\s+disclosure\b"
    r"|\b(?:earn|receive|get)\s+(?:a\s+)?(?:small\s+)?commission\b"
    r"|\bcommission\s+at\s+no\s+(?:extra|additional)\s+cost\b"
    r"|\bqualifying\s+purchases\b"
    r"|\b(?:are|contain(?:s)?|include(?:s)?)\s+affiliate\s+links?\b"
    r")",
    re.IGNORECASE,
)
EP07_NGRAM_SIZE = 4
EP07_NGRAM_MAX_OCCURRENCES = 2
EP07_NGRAM_MIN_CONTENT_TOKENS = 2
EP07_DOLLAR_MAX_QUARTERS = 3
EP07_NGRAM_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by", "can", "could",
    "did", "do", "does", "for", "from", "had", "has", "have", "he", "her", "him", "his", "how",
    "i", "if", "in", "into", "is", "it", "its", "just", "may", "might", "more", "most", "must",
    "no", "not", "of", "on", "or", "our", "out", "over", "she", "should", "so", "some", "than",
    "that", "the", "their", "them", "then", "there", "these", "they", "this", "to", "too", "up",
    "us", "very", "was", "we", "were", "what", "when", "where", "which", "who", "why", "will",
    "with", "would", "you", "your",
}
EP07_SENTENCE_SPLIT_RE = re.compile(r"[.!?\n]+")
EP07_NGRAM_TOKEN_RE = re.compile(
    r"\$\d+(?:,\d{3})*(?:\.\d+)?|\d+(?:[,\.]\d+)*%?|[a-z]+(?:'[a-z]+)?"
)
EP07_DOLLAR_TOKEN_RE = re.compile(r"\$\d+(?:,\d{3})*(?:\.\d+)?")
EP07_RAW_ONE_CENT_RE = re.compile(r"(?<![\w$])\$0\.01(?!\d)")
EP07_ADJECTIVAL_DOLLAR_RE = re.compile(
    r"(?<![\w$])(\$\d+(?:,\d{3})*(?:\.\d+)?)\s+([A-Za-z][A-Za-z'-]*)"
)
EP07_TTS_SAFE_POST_CURRENCY_WORDS = {
    "a", "an", "the",
    "in", "on", "for", "per", "to", "from", "of", "at", "by", "with", "without", "into", "onto",
    "out", "off", "over", "under", "above", "below", "between", "through", "across", "around",
    "before", "after", "during", "until", "since", "near", "against", "toward", "towards", "about",
    "as", "than", "like", "versus", "vs", "and", "or", "nor", "but", "yet", "so", "because",
    "while", "when", "where", "if", "unless", "though", "although", "that", "which", "who", "whose",
    "more", "less", "extra", "fewer", "away", "back", "down", "up", "left", "right", "only", "just",
    "alone", "total", "net", "gross", "pure", "flat", "straight", "each", "every", "apiece",
    "monthly", "weekly", "daily", "yearly", "annually", "today", "tonight", "tomorrow", "yesterday",
    "now", "then", "again", "already", "still", "here", "there", "instead", "overall", "plus",
    "minus", "times", "worth", "short", "richer", "poorer", "higher", "lower", "cheaper", "faster",
    "sooner", "later", "cash",
    "hundred", "thousand", "million", "billion", "trillion",
    "is", "are", "was", "were", "be", "been", "being", "feels", "feel", "felt", "sounds", "sound",
    "looks", "look", "seems", "seem", "means", "mean", "equals", "equal", "costs", "cost", "buys",
    "buy", "pays", "pay", "saves", "save", "goes", "go", "went", "gets", "get", "got", "turns",
    "turn", "becomes", "become", "makes", "make", "takes", "take", "gives", "give", "adds", "add",
    "drops", "drop", "stays", "stay", "sits", "sit", "grows", "grow", "drains", "drain", "burns",
    "burn", "leaves", "leave", "does", "do", "did", "has", "have", "had", "can", "could", "will",
    "would", "shall", "should", "may", "might", "must", "can't", "won't", "doesn't", "didn't",
    "isn't", "aren't", "wasn't", "weren't",
    "lost", "saved", "spent", "owed", "paid", "wasted", "burned", "earned", "kept", "gone", "missing",
    "you", "your", "we", "our", "they", "their", "he", "his", "she", "her", "it", "its", "i", "my",
}
EP07_PCT_EQUATION_RE = re.compile(
    r"\$(\d+(?:,\d{3})*(?:\.\d+)?)"
    r"(?:\s+(?!and\b|or\b)[A-Za-z][A-Za-z0-9._-]{0,12}){0,2}"
    r"\s*([+\-])\s*"
    r"(?:(\d+(?:\.\d+)?)\s*%?\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%)"
    r"\s*=\s*\$(\d+(?:,\d{3})*(?:\.\d+)?)",
    re.IGNORECASE,
)
EP07_PCT_ARITHMETIC_TOL = 0.02
EP07_BAR_MIN_GAP_PX = 16.0
EP07_BAR_ID_RE = re.compile(r"^(?:b|bar|col|column)[_-]?\d+$", re.IGNORECASE)
EP07_PCT_TOKEN_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
EP07_SVG_BLOCK_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.IGNORECASE | re.DOTALL)
EP07_SCRIPT_BLOCK_RE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)
EP07_STYLE_OR_SCRIPT_RE = re.compile(r"<(?:script|style)\b[^>]*>.*?</(?:script|style)>", re.IGNORECASE | re.DOTALL)
EP07_HTML_TAG_RE = re.compile(r"<[^>]+>")
EP07_JS_GET_ELEM_RE = re.compile(
    r"\b(\w+)\s*=\s*document\.getElementById\(\s*['\"]([^'\"]+)['\"]\s*\)"
)
EP07_JS_MAX_MULT_RE = re.compile(
    r"\b(\w+)\s*=\s*(\d+(?:\.\d+)?)\s*\*\s*[A-Za-z_]\w*"
)
EP07_JS_SET_ATTR_RE = re.compile(
    r"(\w+)\.setAttribute\(\s*['\"](height|y)['\"]\s*,\s*([^\n;]+)\)"
)
EP07_ASSUMED_VIEWER_DOLLAR_RE = re.compile(
    r"(?:"
    r"\b(?:you(?:'re|\s+are|\s+actually|\s+quietly|\s+silently|\s+secretly|\s+easily)?\s+"
    r"(?:lose|losing|lost|spend|spending|spent|waste|wasting|wasted|pay|paying|paid|"
    r"bleed|bleeding|burn|burning|drop|dropping|blow|blowing))\s+"
    r"(?:up\s+to\s+|over\s+|nearly\s+|around\s+|about\s+)?\$\d+(?:,\d{3})*(?:\.\d+)?"
    r"|\b(?:losing|lose|loses|lost|costing|costs?|draining|drains?|wasting|wastes?|"
    r"bleeding|bleeds?|burning|burns?|robbing|robs?)\s+"
    r"(?:you|your\s+(?:wallet|paycheck|budget|account|pocket|bank|money))\s+"
    r"(?:up\s+to\s+|over\s+|nearly\s+|around\s+|about\s+)?\$\d+(?:,\d{3})*(?:\.\d+)?"
    r"|\b(?:trick|tricks|tricking|push|pushes|pushing|force|forces|forcing|make|makes|making|"
    r"get|gets|getting)\s+you\s+(?:into\s+|to\s+)?"
    r"(?:losing|lose|spending|spend|paying|pay|wasting|waste)\s+"
    r"(?:up\s+to\s+|over\s+|nearly\s+|around\s+|about\s+)?\$\d+(?:,\d{3})*(?:\.\d+)?"
    r")",
    re.IGNORECASE,
)
EP07_RECURRING_LOSS_DOLLAR_RE = re.compile(
    r"\b(?:losing|lose|loses|lost|draining|drains?|wasting|wastes?|"
    r"bleeding|bleeds?|burning|burns?|spending|spends?|(?:costing|costs?)\s+(?:you|your\s+\w+))\s+"
    r"(?:you\s+|your\s+\w+\s+)?"
    r"(?:up\s+to\s+|over\s+|nearly\s+|around\s+|about\s+)?\$\d+(?:,\d{3})*(?:\.\d+)?"
    r"(?:\s+(?:a|per|every)\s+(?:year|month|week|day)|/yr|/year|/mo|/month|\s+(?:yearly|monthly|annually))",
    re.IGNORECASE,
)
EP07_EXAMPLE_SUBJECT_RE = re.compile(
    r"\b(?:sam|claire|victor|ben|hannah|leo|clara|grant|dealer|he|she|his|her|"
    r"mit|duke|yale|cornell|economist|williams-sonoma|students?|buyers?|shoppers?)\b",
    re.IGNORECASE,
)
EP07_OPENING_HOOK_SCENES = 6
EP07_B1_MAX_WORDS_PER_SENTENCE = 17
EP07_B1_MAX_COMMAS_PER_SENTENCE = 2
EP07_NUMERIC_COMMA_RE = re.compile(r"(?<=\d),(?=\d{3}\b)")
EP07_B1_BANNED_JARGON = (
    "asymmetrically dominated",
    "asymmetric dominance",
    "hedonic adaptation",
    "payment decoupling",
    "hyperbolic discounting",
    "cognitive dissonance",
    "cognitive friction",
    "choice architecture",
    "status quo bias",
    "salience bias",
    "loss aversion bias",
    "financial optimization",
    "business model",
    "ubiquitous",
    "insidious",
    "exacerbate",
    "exacerbates",
    "exacerbated",
    "exacerbating",
    "proliferation",
    "counterintuitive",
    "counterintuitively",
    "tactile",
    "placard",
    "placards",
    "replication",
    "replications",
    "inferior",
    "dichotomy",
    "paradigm",
    "juxtaposition",
    "ameliorate",
    "mitigate",
    "mitigates",
    "mitigating",
    "perpetuate",
    "perpetuates",
    "unprecedented",
    "synergy",
    "profitability",
    "subconsciously",
    "manifestation",
    "empirical",
    "empirically",
    "phenomenon",
    "phenomena",
    "methodology",
    "disproportionate",
    "disproportionately",
    "consequently",
    "nevertheless",
    "furthermore",
    "notwithstanding",
    "whereas",
    "albeit",
    "quintessential",
    "pervasive",
    "ramifications",
    "predominantly",
    "inconspicuous",
    "superfluous",
    "detrimental",
    "lucrative",
    "arbitrary",
    "arbitrarily",
    "inherently",
    "susceptible",
    "predisposed",
    "discrepancy",
    "commensurate",
    "exorbitant",
    "extravagant",
    "frivolous",
    "ostentatious",
)
EP07_B1_BANNED_JARGON_PATTERNS = [
    (term, re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE))
    for term in EP07_B1_BANNED_JARGON
]
PACKAGING_MAX_THUMBNAIL_WORDS = 3
PACKAGING_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "did", "do", "does",
    "for", "from", "had", "has", "have", "how", "i", "if", "in", "into", "is",
    "it", "its", "of", "on", "or", "our", "so", "that", "the", "their", "them",
    "they", "this", "to", "us", "was", "we", "were", "what", "when", "where",
    "who", "why", "will", "with", "you", "your",
}
NO_TEXT_PLACEHOLDERS = {"", "none", "no text", "n/a", "na", "zero text"}
EMPTY_FIELD_PLACEHOLDERS = {"", "none", "n/a", "na", "tbd", "todo", "null"}
BACKTICK_RE = re.compile(r"`([^`]+)`")
PACK_TITLE_RE = re.compile(r"^\s*-\s*\*\*Exact Title:\*\*\s*(.+)$", re.IGNORECASE)
PACK_THUMB_RE = re.compile(r"^\s*-\s*\*\*Thumbnail Text:\*\*\s*(.+)$", re.IGNORECASE)
PACK_RANK_RE = re.compile(r"^\s*###\s*(.+)$")

INTRO_FAST_WINDOW_SEC = 20.0
INTRO_MAX_SCENE_SEC = 2.5
INTRO_NO_CTA_WINDOW_SEC = 30.0
GLOBAL_MAX_STATIC_HOLD_SEC = 4.0
BASE_WORDS_PER_SEC = 2.4
EPISODE_NUM_RE = re.compile(r"(?:^|[_\-/])ep0*(\d+)(?:[_\-]|$)", re.IGNORECASE)
MICROCUT_PROMPT_RE = re.compile(r"\b(?:micro[-\s]?cut|micro[-\s]?beat|sub[-\s]?panel|split[-\s]?panel)\b", re.IGNORECASE)
STATIC_OVERRIDE_PROMPT_RE = re.compile(
    r"\b(?:micro[-\s]?cut|micro[-\s]?beat|sub[-\s]?panel|split[-\s]?panel|overlay[-\s]?cut|motion[-\s]?overlay|cutaway)\b",
    re.IGNORECASE,
)
NUMERIC_TOKEN_RE = re.compile(r"\$?\d+(?:[,\.]\d+)*%?")
CHAR_REF_TOKEN_RE = re.compile(r"@CHAR_REF(?:_[A-Za-z0-9]+)*")
SECONDARY_CHAR_CSV_COLS = ("character_refs", "secondary_characters", "characters")
BG_HUMAN_CSV_COLS = (
    "has_background_humans",
    "has_unnamed_humans",
    "unnamed_humans",
    "background_humans",
)
EP06_FALLBACK_ACTIVE_CAST = {
    "@CHAR_REF": {"sam"},
    "@CHAR_REF_CLAIRE": {"claire"},
    "@CHAR_REF_VICTOR": {"victor"},
    "@CHAR_REF_BEN": {"ben"},
    "@CHAR_REF_HANNAH": {"hannah"},
    "@CHAR_REF_LEO": {"leo"},
    "@CHAR_REF_CLARA": {"clara"},
    "@CHAR_REF_GRANT": {"doctor grant", "dr. grant", "dr grant", "grant"},
    "@CHAR_REF_DOCTOR_GRANT": {"doctor grant", "dr. grant", "dr grant", "grant"},
    "@CHAR_REF_DEALER": {"dealer"},
}
EP06_FALLBACK_LEGACY_HANDLES = {"@CHAR_REF_MARCUS"}
EP06_FALLBACK_LEGACY_NAMES = {"marcus"}
EP06_NON_NAME_WORDS = {
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december",
    "the", "this", "that", "these", "those", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "he", "she", "they", "we", "you", "it", "his", "her", "their", "our", "your", "both", "each", "every", "some", "many",
    "several", "few", "another", "other", "others", "all", "most", "none", "zero", "everyone", "everybody", "someone",
    "somebody", "anyone", "anybody", "nobody", "nothing", "everything", "something", "neither", "either",
    "however", "instead", "still", "yet", "soon", "later", "before", "after", "when", "while", "where", "because", "since",
    "until", "unless", "although", "though", "even", "just", "only", "maybe", "perhaps", "almost", "nearly", "already",
    "always", "never", "often", "sometimes", "usually", "really", "actually", "quietly", "slowly", "quickly", "finally",
    "eventually",
    "close", "wide", "medium", "extreme", "dynamic", "clean", "bright", "warm", "cool", "soft", "crisp", "bold", "sunny",
    "sunlit", "dim", "dark", "light", "quiet", "busy", "modern", "simple", "cute", "tall", "short", "small", "large", "big",
    "tiny", "giant", "sleek", "glossy", "glowing", "floating", "smiling", "frowning", "puzzled", "startled", "cheerful",
    "friendly", "skeptical", "calm", "happy", "sad", "angry", "worried", "eager", "joyful", "grinning", "clothed",
    "inside", "outside", "behind", "beside", "across", "above", "below", "around", "between", "beneath", "under", "over",
    "near", "next", "left", "right", "center", "foreground", "background", "top", "bottom", "front", "back", "side",
    "first", "second", "third", "last", "final", "now", "then", "here", "there", "meanwhile", "suddenly", "today", "tomorrow",
    "yesterday", "tonight", "morning", "evening", "night",
    "scene", "shot", "view", "frame", "panel", "camera", "style", "lighting", "safety", "quest", "step", "steps", "rule",
    "rules", "part", "phase", "stage", "level", "point", "zone", "area", "mode", "plan", "plans", "method", "system",
    "systems", "law", "effect", "bias", "trap", "traps", "loop", "gap", "shift", "switch", "brake", "mirror", "shield",
    "vault", "alarm", "meter", "gauge", "scale", "lever", "wheel", "timer", "clock", "chart", "charts", "graph", "graphs",
    "diagram", "infographic", "card", "cards", "badge", "icon", "arrow", "arrows", "line", "lines", "bar", "bars", "column",
    "stack", "stacks", "pile", "piles", "row", "rows", "split", "unified",
    "white", "black", "blue", "red", "green", "yellow", "gold", "golden", "silver", "gray", "grey", "brown", "orange",
    "purple", "pink", "coral", "mint", "teal", "cyan", "navy", "slate", "cream", "beige", "cobalt", "emerald", "crimson",
    "amber", "mustard", "sage", "terracotta", "plum", "olive", "khaki", "pastel",
    "paper", "cash", "money", "coin", "coins", "bill", "bills", "dollar", "dollars", "phone", "smartphone", "screen",
    "terminal", "register", "kiosk", "machine", "laptop", "app", "apps", "alert", "alerts", "button", "calendar", "billboard",
    "sign", "signs", "tag", "tags", "ticket", "envelope", "folder", "notebook", "invoice", "wallet", "purse", "bag", "tote",
    "basket", "cart", "desk", "table", "chair", "bed", "sofa", "couch", "door", "window", "wall", "floor", "shelf", "counter",
    "car", "cars", "hatchback", "truck", "bus", "train", "bike", "elevator", "treadmill", "gear", "ratchet", "brain", "mind",
    "heart", "hand", "hands", "finger", "eye", "eyes", "head", "arm", "leg", "jar", "bowl", "box", "cup", "mug", "plate",
    "tray", "bottle", "glass", "coffee", "latte", "croissant", "blender", "receipt", "receipts", "paycheck", "paychecks",
    "salary", "raise", "raises", "bonus", "budget", "account", "accounts", "bank", "banks", "store", "stores", "shop",
    "shops", "cafe", "diner", "office", "apartment", "kitchen", "room", "bedroom", "home", "house", "building", "street",
    "sidewalk", "city", "market", "auditorium", "studio", "lab", "showroom", "university", "hospital", "school",
    "crowd", "crowds", "people", "folks", "shopper", "shoppers", "worker", "workers", "employee", "employees", "customer",
    "customers", "consumer", "consumers", "researcher", "researchers", "scientist", "scientists", "doctor", "doctors",
    "economist", "economists", "psychologist", "psychologists", "student", "students", "teacher", "teachers", "professor",
    "professors", "friend", "friends", "neighbor", "neighbors", "coworker", "coworkers", "colleague", "colleagues",
    "manager", "managers", "boss", "bosses", "cashier", "cashiers", "barista", "baristas", "driver", "drivers", "clerk",
    "clerks", "teller", "tellers", "waiter", "waiters", "waitress", "waitresses", "server", "servers", "chef", "chefs",
    "baker", "bakers", "passerby", "passersby", "pedestrian", "pedestrians", "audience", "bidder", "bidders", "viewer",
    "viewers", "buyer", "buyers", "seller", "sellers", "earner", "earners", "spender", "spenders", "saver", "savers",
    "investor", "investors", "borrower", "borrowers", "lender", "lenders", "human", "humans", "person", "persons",
    "figure", "figures", "character", "characters", "stickman", "stickmen", "man", "men", "woman", "women", "guy", "guys",
    "girl", "girls", "boy", "boys", "adult", "adults", "kid", "kids", "child", "children", "teen", "teens", "toddler",
    "baby", "parent", "parents", "mother", "father", "spouse", "husband", "wife", "roommate", "patient", "coach", "ceo",
    "salesperson", "merchant", "vendor", "broker", "advisor", "banker", "analyst", "executive", "founder", "owner",
    "intern", "client", "guest", "visitor", "stranger", "patron", "guard", "officer", "judge", "lawyer", "attorney",
    "accountant", "landlord", "tenant", "realtor", "mechanic", "plumber", "courier", "janitor", "americans",
    "america", "europe", "london", "tokyo", "boston", "stanford", "harvard", "carnegie", "mellon", "northwestern", "chicago",
    "main", "face", "parkinson", "diderot", "thaler", "prelec", "loewenstein", "kahneman", "tversky", "soman", "lendingclub",
    "celtics", "pay", "payment", "payments", "pain", "pleasure", "dopamine", "friction", "credit", "debit", "debt", "loan",
    "loans", "lease", "mortgage", "tax", "taxes", "fee", "fees", "rent", "income", "wealth", "inflation", "lifestyle",
    "comfort", "status", "impulse", "stress", "fear", "envy", "pride", "shame", "guilt", "trust", "luck", "hope", "truth",
    "reality", "illusion", "trick", "price", "cost", "value", "profit", "loss", "growth", "creep", "leak", "leaks",
    "research", "science", "data", "studies", "study", "numbers", "math", "habit", "habits", "choice", "choices", "work",
    "life", "time", "year", "years", "week", "weeks", "day", "days", "month", "months", "hour", "hours", "minute", "minutes",
    "second", "seconds", "companies", "brands", "spending", "saving", "savings",
}
EP06_NAMED_CHAR_RE = re.compile(
    r"\b(?:man|woman|guy|girl|person|friend|coworker|colleague|neighbor|boss|manager|barista|cashier|"
    r"shopper|earner|worker|buyer|customer|student|teacher|doctor|professor|scientist|economist|clerk|"
    r"driver|agent|host|spender|saver|character|stick[-\s]?figure|stickman|salesperson|dealer|"
    r"researcher|narrator|client|patient|partner|founder|ceo|owner|employee|intern)\s+"
    r"(?:named|called)\s+([A-Z][a-z]{2,15})\b"
)
EP06_MEET_CHAR_RE = re.compile(
    r"\b(?:Meet|Picture|Imagine|Watch|Follow)\s+([A-Z][a-z]{2,15})"
    r"(?:,|\s+(?:a|an|the|who|at|in|on|with|is|was|earns|spends|buys|taps|pays|gets|has|wants|"
    r"works|lives|saves|loses|walks|stands|sits|holds|looks|smiles|tries|starts|decides|opens|checks)\b)"
)
EP06_VP_SUBJECT_CHAR_RE = re.compile(
    r"(?:^|[.,;:\s])([A-Z][a-z]{2,15})\s+(?:stands|sits|walks|leans|holds|points|taps|smiles|frowns|"
    r"looks|stares|reaches|hands|pushes|pulls|carries|grabs|waves|nods|shakes|runs|steps|enters|exits|"
    r"opens|closes|scrolls|clicks|pays|buys|checks|counts|watches|talks|speaks|laughs|sighs|recoils|"
    r"shrugs|gestures|pours|serves|claps|cheers|types|writes|reads|drives|rides|lifts|drops|throws|"
    r"catches|wears|dances|jumps|kneels|crouches|lounges)\b"
)
EP06_NARR_SUBJECT_CHAR_RE = re.compile(
    r"(?:^|[.,;:\s\"'])([A-Z][a-z]{2,15})\s+(?:earns|spends|buys|taps|pays|gets|wants|works|lives|"
    r"saves|loses|walks|stands|sits|holds|looks|smiles|frowns|tries|starts|decides|opens|checks|"
    r"leases|drives|rents|owes|borrows|invests|swipes|orders|cancels|upgrades|celebrates|regrets|"
    r"realizes|notices|feels|thinks|believes|assumes|promises|swears|brags|boasts|panics|freezes|"
    r"sighs|laughs|nods|shrugs|points|reaches|grabs|hands|pulls|pushes|carries|drops|counts|watches|"
    r"talks|speaks|types|writes|reads|wears)\b"
)
EP06_NEGATED_HUMANS_RE = re.compile(
    r"\b(?:no|zero|without|empty\s+of)\s+(?:people|humans?|characters?|figures?|stick[-\s]?figures?|"
    r"crowds?|shoppers?|customers?|workers?|staff|baristas?|cashiers?|passersby|pedestrians?|audience|bidders?)\b",
    re.IGNORECASE,
)
EP06_CAST_APPOSITIVE_RE = re.compile(
    r"@CHAR_REF(?:_(?!BG\b)[A-Za-z0-9]+)*\s*(?:,\s*(?:a|an|the)\s+[^,.;:()]{1,65}(?=[,.;:()])|\([^)]{1,65}\))",
    re.IGNORECASE,
)
EP06_PEERS_VERB_RE = re.compile(
    r"(?:@CHAR_REF(?:_[A-Za-z0-9]+)*|\b(?:figure|stick[-\s]?figure|stickman|he|she|it))\s+peers\b"
    r"|\bpeers\s+(?:down|up|at|in|into|through|over|out|across|around|behind|inside|closely|curiously|"
    r"nervously|eagerly|warily|anxiously|forward|back|from|past)\b",
    re.IGNORECASE,
)
EP06_OBJECT_COMPOUND_RE = re.compile(
    r"\b(?:"
    r"(?:a\s+)?couple\s+of\b|"
    r"peer\s+pressure\b|"
    r"family\s+(?:budget|budgets|plan|plans|bill|bills|expense|expenses|income|car|home|house|dinner|meal|notebook|spreadsheet|folder|account|accounts|savings|finances)\b|"
    r"student\s+(?:loan|loans|debt|debts|bill|bills|id|card|cards|discount|discounts|budget|account)\b|"
    r"(?:men's|women's|man's|woman's|child's|children's|kid's|kids'|couple's|family's)\s+[a-z-]+\b|"
    r"(?:empty\s+|vacant\s+|unmanned\s+|unoccupied\s+|clean\s+|bright\s+|wooden\s+|modern\s+)?"
    r"(?:cashier|barista|clerk|teller|receptionist|checkout|customer|shopper|waiter|waitress|server|"
    r"chef|baker|manager|boss|doctor|nurse|teacher|professor|student|worker|employee|driver|passenger|"
    r"banker|dealer|vendor|agent|owner|client|guest|visitor|host)(?:'s|s')?\s+"
    r"(?:counter|counters|desk|desks|station|stations|register|registers|lane|lanes|line|lines|"
    r"booth|booths|kiosk|kiosks|window|windows|office|offices|room|rooms|chair|chairs|seat|seats|"
    r"table|tables|tray|trays|bag|bags|tote|totes|basket|baskets|cart|carts|screen|screens|terminal|"
    r"terminals|machine|machines|sign|signs|badge|badges|uniform|uniforms|apron|aprons|hat|hats|"
    r"helmet|helmets|coat|coats|lamp|lamps|license|licenses|door|doors|bell|bells|area|areas|zone|"
    r"zones|lounge|lounges|parking|space|spaces|spot|spots|menu|menus|receipt|receipts|"
    r"service\s+desk|service\s+counter)\b)",
    re.IGNORECASE,
)
EP06_ICON_METAPHOR_RE = re.compile(
    r"\b(?:tiny\s+|miniature\s+|small\s+|cartoon\s+)?(?:stick[-\s]?figure|human|person|shopper|people|crowd)\s+"
    r"(?:icon|icons|dot|dots|pictogram|symbol|symbols|badge|badges|marker|markers|avatar|avatars)\b",
    re.IGNORECASE,
)
EP06_NON_HUMAN_CROWD_RE = re.compile(
    r"\b(?:speech[-\s]?bubble|thought[-\s]?bubble|bubble|icon|cloud|coin|card|bill|star|box|paper|arrow)\s+crowds?\b",
    re.IGNORECASE,
)
EP06_UNNAMED_HUMAN_RE = re.compile(
    r"\b(?:"
    r"baristas?|cashiers?|clerks?|tellers?|waiters?|waitresses?|chefs?|bakers?|bartenders?|"
    r"managers?|bosses?|coworkers?|colleagues?|employees?|workers?|staffers?|interns?|recruiters?|interviewers?|receptionists?|"
    r"shoppers?|customers?|buyers?|sellers?|clients?|patrons?|diners|guests?|visitors?|neighbors?|strangers?|peers?|"
    r"friends?|spouses?|husbands?|wi(?:fe|ves)|roommates?|patients?|coach(?:es)?|ceos?|"
    r"passerby|passersby|pedestrians?|commuters?|passengers?|cyclists?|joggers?|"
    r"researchers?|scientists?|professors?|teachers?|students?|doctors?|nurses?|economists?|analysts?|bankers?|advisors?|brokers?|"
    r"salesperson|salespeople|salesman|saleswoman|auctioneers?|bidders?|vendors?|merchants?|landlords?|tenants?|realtors?|"
    r"mechanics?|plumbers?|contractors?|guards?|officers?|judges?|lawyers?|attorneys?|accountants?|executives?|founders?|"
    r"couriers?|janitors?|postman|mailman|deliveryman|"
    r"crowds?|audience|spectators?|onlookers?|bystanders?|people|persons?|humans?|folks|citizens?|voters?|taxpayers?|"
    r"couple|family|families|parents?|mother|father|mom|dad|child|children|kids?|teens?|teenagers?|toddlers?|bab(?:y|ies)|adults?|"
    r"men|women|man|woman|guys?|girls?|boys?|"
    r"lottery\s+winners?|"
    r"(?:clothed|male|female|smiling|grinning|seated|eating|hungry)\s+diner|"
    r"(?:tow\s+truck|delivery|taxi|cab|bus|truck|car|smiling|friendly|cheerful|clothed|male|female)\s+driver|drivers|"
    r"(?:restaurant|cafe|diner|smiling|friendly|cheerful|clothed|male|female|food)\s+server|"
    r"(?:real\s+estate|travel|insurance|ticket|leasing|sales|support|customer|clothed|male|female|smiling|friendly)\s+agent|"
    r"(?:peer|office|background|unnamed|one[-\s]?off|extra|other|another|clothed|male|female|smiling|grinning|eager|joyful|friendly|cheerful)(?:\s+[a-z-]+){0,2}\s+(?:stick[-\s]?figures?|stickm[ae]n|figures?|characters?)"
    r")\b",
    re.IGNORECASE,
)
EP06_SKIN_NEGATION_CLAUSE_RE = re.compile(
    r"\b(?:strictly\s+)?(?:no|zero|without|never|avoid)"
    r"(?:\s+(?:use|using|show|showing|render|rendering|draw|drawing|apply|applying|give|giving|add|adding))?\s+"
    r"(?:(?:realistic|non[-\s]?white|tan|tanned|peach|peachy|brown|beige|olive|bronze|bronzed|caramel|"
    r"ebony|ivory|fair|rosy|pinkish|pink|yellowish|golden|dark|medium|light|warm|natural|human|lifelike|"
    r"tinted|colored|shaded|flesh[-\s]?toned?|flesh[-\s]?colored?|skin[-\s]?toned?|or|and)[,\s/]+){1,25}"
    r"skin(?:[-\s]+tones?|[-\s]?toned?)?\b",
    re.IGNORECASE,
)
EP06_FORBIDDEN_SKIN_TONE_PATTERNS = [
    (
        "non-white/realistic skin tone",
        re.compile(
            r"\b(?:tan|tanned|peach|peachy|brown|beige|olive|bronze|bronzed|caramel|ebony|ivory|"
            r"fair|pale\s+peach|rosy|pinkish|pink|yellowish|golden|warm|dark|medium|light|"
            r"natural|realistic|human|lifelike|shaded|colored|tinted)\s+skin(?:\s+tones?)?\b",
            re.IGNORECASE,
        ),
    ),
    ("flesh-toned/flesh-colored", re.compile(r"\bflesh[-\s]?(?:ton(?:ed?|es?)|color(?:ed?)?)\b", re.IGNORECASE)),
    (
        "skin-toned",
        re.compile(
            r"(?<!no\s)(?<!zero\s)(?<!without\s)(?<!white\s)\bskin[-\s]?ton(?:ed?|es?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "tinted complexion/limbs",
        re.compile(
            r"\b(?:tan|peach|brown|beige|olive|bronze|caramel|flesh)[-\s]?"
            r"(?:faced|complexion|hands?|arms?|legs?|neck)\b",
            re.IGNORECASE,
        ),
    ),
]
EP06_PURE_WHITE_SKIN_RE = re.compile(
    r"\bpure\s+white\s+(?:(?:round\s+)?heads?\s*(?:and|/|&)\s*(?:pure\s+)?(?:white\s+)?)?skin\b",
    re.IGNORECASE,
)
SUBSCRIBE_PITCH_PATTERNS = [
    ("subscribe", re.compile(r"\b(?:subscribe|subscribing|subscribers?)\b", re.IGNORECASE)),
    ("like_and_subscribe", re.compile(r"\blike\s+(?:and|&)\s+subscribe\b", re.IGNORECASE)),
    ("hit_bell_or_subscribe", re.compile(r"\b(?:hit|click|smash|tap|press)\s+(?:the\s+)?(?:like|bell|subscribe|notification)\b", re.IGNORECASE)),
    ("notification_bell", re.compile(r"\b(?:notification\s+bell|turn\s+on\s+notifications)\b", re.IGNORECASE)),
    ("drop_a_like", re.compile(r"\bdrop\s+a\s+like\b", re.IGNORECASE)),
    ("channel_growth_cta", re.compile(r"\b(?:join|support)\s+(?:this|the|our)\s+channel\b", re.IGNORECASE)),
]
SCENE1_BUMPER_PATTERNS = [
    ("channel_logo", re.compile(r"\b(?:channel|youtube|intro|opening|outro|watermark|corner|animated|spinning)\s+logo\b", re.IGNORECASE)),
    ("logo_bumper_or_sting", re.compile(r"\blogo\s+(?:animation|reveal|intro|sting|bumper|splash|screen|overlay|watermark|card)\b", re.IGNORECASE)),
    ("brand_sting_or_bumper", re.compile(r"\bbrand\s+(?:sting|bumper|intro|splash)\b", re.IGNORECASE)),
    ("intro_bumper_or_sting", re.compile(r"\b(?:intro|opening|channel|video)\s+(?:bumper|sting|animation|trailer|splash)\b", re.IGNORECASE)),
    ("bumper_clip", re.compile(r"\bbumper\s+(?:animation|clip|screen|sting|intro|card)\b", re.IGNORECASE)),
    ("title_card_bumper", re.compile(r"\btitle\s+card\s+(?:bumper|intro|sting)\b", re.IGNORECASE)),
    ("channel_intro", re.compile(r"\bchannel\s+intro\b", re.IGNORECASE)),
    ("paid_intro_saas", re.compile(r"\b(?:placeit|videohive)\b", re.IGNORECASE)),
    ("welcome_back_channel", re.compile(r"\bwelcome\s+back\s+to\s+(?:the\s+|my\s+|our\s+)?channel\b", re.IGNORECASE)),
]
VISUAL_LOCK_KEYS = (
    "thumb_primary_subject",
    "thumb_color_palette",
    "thumb_key_prop",
)
CLICK_CONFIDENCE_KEYS = (
    "expectation_contract",
    "exceed_mechanism",
)
ALL_PACKAGING_LOCK_KEYS = VISUAL_LOCK_KEYS + CLICK_CONFIDENCE_KEYS
REQUIRED_PACKAGING_LOCK_KEYS = ("locked_title",) + ALL_PACKAGING_LOCK_KEYS
PACK_LOCK_FIELD_PATTERNS = {
    key: re.compile(
        rf"^\s*-\s*\*\*(?:`?{re.escape(key)}`?|{re.escape(key.replace('_', ' '))}):?\*\*\s*:?\s*(.+)$",
        re.IGNORECASE,
    )
    for key in ALL_PACKAGING_LOCK_KEYS
}
HEX_COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")

THUMB_MIN_WORDS = 50
THUMB_MAX_WORDS = 135
THUMB_REQUIRED_VARIANTS = ("A", "B", "C")
THUMB_VARIANT_HEADING_RE = re.compile(r"^\s*#{2,3}\s+(?:Variant|Option)\s+([ABC])\b(.*)$", re.IGNORECASE)
THUMB_H1_TITLE_RE = re.compile(r"^\s*#\s+Thumbnail\s+Prompts?\s*(?:[—–\-:]\s*(?:EP\d+\s*:\s*)?)?(.+)$", re.IGNORECASE)
THUMB_CODE_BLOCK_RE = re.compile(r"```(?:[a-zA-Z0-9_-]*)?\s*\n(.*?)\n```", re.DOTALL)
THUMB_TARGET_TITLE_RE = re.compile(
    r"^\s*-\s*\*\*(?:Target|Exact|Paired)\s+Title:?\*\*\s*:?\s*(.+)$",
    re.IGNORECASE,
)
THUMB_TEXT_META_RE = re.compile(
    r"^\s*-\s*\*\*Thumbnail\s+Text:?\*\*\s*:?\s*(.+)$",
    re.IGNORECASE,
)
THUMB_QUOTED_TEXT_RE = re.compile(r'"([^"\n]+)"')
THUMB_AVOID_RE = re.compile(r"\bAvoid\s*:\s*(.+)", re.IGNORECASE | re.DOTALL)
THUMB_STYLE_2D_RE = re.compile(r"\b2d\b", re.IGNORECASE)
THUMB_STYLE_STICK_RE = re.compile(r"\b(?:stick[-\s]?figures?|stickman|stickmen)\b", re.IGNORECASE)
THUMB_SPATIAL_ZONE_RE = re.compile(r"\b(?:left|right|foreground)\b", re.IGNORECASE)
THUMB_BG_CONTRAST_RE = re.compile(
    r"\b(?:desaturated|muted|high[-\s]?contrast|rim\s+lighting)\b",
    re.IGNORECASE,
)
THUMB_CAMERA_ANGLE_RE = re.compile(
    r"\b(?:low[-\s]?angle|high[-\s]?angle|eye[-\s]?level|close[-\s]?up)\b",
    re.IGNORECASE,
)
THUMB_FORBIDDEN_CLI_FLAGS = [
    ("--ar", re.compile(r"(?:^|\s)--ar(?:\s|$|=)", re.IGNORECASE)),
    ("--no", re.compile(r"(?:^|\s)--no(?:\s|$|=)", re.IGNORECASE)),
    ("--chaos", re.compile(r"(?:^|\s)--chaos(?:\s|$|=)", re.IGNORECASE)),
    ("--weird", re.compile(r"(?:^|\s)--weird(?:\s|$|=)", re.IGNORECASE)),
    ("--stylize", re.compile(r"(?:^|\s)--stylize(?:\s|$|=)", re.IGNORECASE)),
    ("--repeat", re.compile(r"(?:^|\s)--repeat(?:\s|$|=)", re.IGNORECASE)),
    ("--v", re.compile(r"(?:^|\s)--v(?:\s+\S|$)", re.IGNORECASE)),
]
THUMB_FORBIDDEN_META_NOISE = [
    ("Dimensions:", re.compile(r"\bDimensions\s*:", re.IGNORECASE)),
    ("Background guidelines:", re.compile(r"\bBackground\s+guidelines\s*:", re.IGNORECASE)),
    ("Engagement Prediction:", re.compile(r"\bEngagement\s+Prediction\s*:", re.IGNORECASE)),
    ("Title Synergy:", re.compile(r"\bTitle\s+Synergy\s*:", re.IGNORECASE)),
    ("CTR notes/label", re.compile(r"\bCTR\s*(?:notes?|prediction|rationale|score)\s*:", re.IGNORECASE)),
    ("Aspect Ratio label", re.compile(r"\bAspect\s+Ratio\s*:", re.IGNORECASE)),
    ("1280x720 pixel spec", re.compile(r"\b1280\s*[x×]\s*720\b", re.IGNORECASE)),
]
FLOW_BATCH_SCENES_FILENAME = "flow_batch_scenes.txt"
FLOW_GRID_HEADER_ANY_RE = re.compile(r"^\s*---\s*GRID\s+([^\s-]+)\s*---\s*$", re.IGNORECASE)
FLOW_SCENE_HEADER_ANY_RE = re.compile(r"^\s*---\s*SCENE\s+([^\s-]+)\s*---\s*$", re.IGNORECASE)
FLOW_SCENE_HEADER_STRICT_RE = re.compile(r"^--- SCENE (\d{3,}) ---$")
FLOW_SCENE_ZERO_TOKEN_RE = re.compile(r"^0+[A-Za-z]*$")
FLOW_SCENE_ZERO_LEAK_RE = re.compile(
    r"\b(?:GRID\s+00[A-Za-z]*|SCENE\s+000+[A-Za-z]*)\b",
    re.IGNORECASE,
)
FLOW_FENCE_LINE_RE = re.compile(r"^\s*```")
FLOW_MD_HEADING_LINE_RE = re.compile(r"^\s*#{1,6}\s+")
MOTION_EXTERNAL_CDN_RE = re.compile(
    r"<(?:script|link)\b[^>]*(?:src|href)\s*=\s*[\"']https?://|@import\s+(?:url\s*\(\s*)?[\"']?https?://",
    re.IGNORECASE,
)
MOTION_V2_EXTERNAL_URL_RE = re.compile(
    r"https?://(?!www\.w3\.org/(?:2000/svg|1999/xlink)\b)[^\s\"'<>)]+",
    re.IGNORECASE,
)
MOTION_RENDER_FRAME_RE = re.compile(r"\b(?:window\.)?renderFrame\b")
MOTION_TOKENS_PATH = Path(__file__).resolve().parent.parent / "config" / "motion_tokens.json"
V2_ALLOWED_MOTION_ARCHETYPES = (
    "stat_hero",
    "split_compare",
    "meter_bar",
    "flow_3step",
    "rule_badge",
)
V2_LABEL_SHORT_MAX_WORDS = 8
LOCKED_PREFERENCES_PATH = Path(__file__).resolve().parent.parent / "config" / "locked_preferences.json"
MOTION_SPECS_PATH = Path(__file__).resolve().parent.parent / "config" / "motion_specs.json"
AUDIO_SPECS_PATH = Path(__file__).resolve().parent.parent / "config" / "audio_specs.json"
EP08_SHAKE_NEGATION_RE = re.compile(
    r"\b(?:no|zero|without|never|avoid)\s+"
    r"(?:screen\s+shake|camera\s+shake|camera\s+jitter|frame\s+wobble|screen\s+wobble|"
    r"shake|jitter|wobble|zoompan|ken\s+burns)\b",
    re.IGNORECASE,
)
EP08_SHAKE_CUE_RE = re.compile(
    r"\b(?:screen\s+shake|camera\s+shake|camera\s+jitter|frame\s+wobble|screen\s+wobble|"
    r"shake\s+effect|jitter\s+effect|zoompan|ken\s+burns)\b",
    re.IGNORECASE,
)
EP08_MOTION_SHAKE_RE = re.compile(
    r"(?:@keyframes\s+[A-Za-z0-9_-]*(?:shake|jitter|wobble)[A-Za-z0-9_-]*"
    r"|\b(?:screen[_-]?shake|camera[_-]?shake|shake[_-]?offset|jitter[_-]?px|wobble[_-]?px)\b)",
    re.IGNORECASE,
)
EP08_SFX_NEGATION_RE = re.compile(
    r"\b(?:no|zero|without|never|avoid)\s+(?:mandatory\s+)?"
    r"(?:transition\s+(?:sfx|audio)|whoosh\s+sfx|swoosh\s+sfx|pop\s+sfx|dry\s+sfx|sfx)\b"
    r"|\bsfx\s+off\b",
    re.IGNORECASE,
)
EP08_TRANSITION_AUDIO_CUE_RE = re.compile(
    r"\b(?:transition\s+(?:sfx|audio)|whoosh\s+sfx|swoosh\s+sfx|pop\s+sfx|"
    r"smash[\s_-]?cut\s+sfx|dry\s+sfx)\b",
    re.IGNORECASE,
)
EP08_TEXT_NEGATION_RE = re.compile(
    r"\b(?:no|zero|without|never|avoid)\s+"
    r"(?:stray\s+)?(?:opening\s+|on[-\s]?screen\s+|overlay\s+|floating\s+|intro\s+)?"
    r"(?:text|labels?|titles?|title\s+cards?|captions?|subtitles?|lower\s+thirds?)\b"
    r"|\btext[-\s]?free\b",
    re.IGNORECASE,
)
EP08_STRAY_OPENING_TEXT_RE = re.compile(
    r"\b(?:opening\s+(?:text|title)|title\s+(?:card|screen|overlay)|text\s+overlay|"
    r"intro\s+text|stray\s+text|on[-\s]?screen\s+(?:text|title)|caption\s+overlay|"
    r"lower\s+third|chapter\s+title|episode\s+title)\b",
    re.IGNORECASE,
)
EP08_STRAY_NARR_PREFIX_RE = re.compile(
    r"^\s*(?:episode\s+\d+|title|chapter\s+\d+|intro)\s*:",
    re.IGNORECASE,
)
EP08_SPOKEN_MULTIPLIER_RE = re.compile(r"\b\d+(?:\.\d+)?\s*[x×]\b", re.IGNORECASE)
EP08_SPOKEN_CURRENCY_SYM_RE = re.compile(r"\$\s*\d+(?:,\d{3})*(?:\.\d+)?|\$")
EP08_SPOKEN_PERCENT_RE = re.compile(r"\d+(?:\.\d+)?\s*%|%")
EP08_SPOKEN_RAW_DIGIT_RE = re.compile(r"\b\d+(?:[,\.]\d+)*(?:s|st|nd|rd|th)?\b|\d+")
EP08_DOLLAR_WORD_RE = re.compile(r"\bdollars?\b", re.IGNORECASE)
EP08_DEFAULT_BANNED_FLAT_TRANSITIONS = (
    "now let's talk about",
    "another reason is",
    "moving on to",
    "next, let's look at",
)
EP08_THREE_PLUS_NAMES_RE = re.compile(
    r"\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\s*,\s*"
    r"([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\s*,?\s+and\s+"
    r"([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\b"
)
EP08_TWO_FULL_NAMES_RE = re.compile(
    r"\b([A-Z][a-z]{2,}\s+[A-Z][a-z]{2,})\s+and\s+([A-Z][a-z]{2,}\s+[A-Z][a-z]{2,})\b"
)
EP08_CITATION_CONTEXT_RE = re.compile(
    r"\b(?:tested|proved|found|showed|studied|ran|discovered|published|measured|tracked|"
    r"asked|checked|explored|examined|demonstrated|wrote|reported|researchers?|"
    r"psychologists?|economists?|scientists?|professors?|study|experiment|paper|lab)\b",
    re.IGNORECASE,
)
EP08_RESEARCHER_SURNAME_ALLOWLIST = {
    "thaler", "prelec", "loewenstein", "kahneman", "tversky", "soman", "diderot", "parkinson",
}
EP08_NON_PERSON_CITATION_WORDS = (
    (EP06_NON_NAME_WORDS - EP08_RESEARCHER_SURNAME_ALLOWLIST)
    | {
        "university", "college", "institute", "school", "department", "center", "centre",
        "foundation", "reserve", "association", "journal", "review", "press", "times",
        "fair", "square", "new", "york", "san", "francisco", "los", "angeles", "princeton",
        "mit", "yale", "duke", "cornell", "jcpenney", "amazon", "google", "apple", "netflix",
        "starbucks", "costco", "walmart", "target", "tea", "juice", "bread", "milk", "eggs",
        "small", "medium", "large", "basic", "plus", "pro", "premium", "gold", "silver",
        "bronze", "cash", "card", "check",
    }
)
EP08_OPENING_SENTENCE_LIMIT = 6
EP08_SENTENCE_SPLIT_RE = re.compile(r"(?:[.!?]+(?:\s+|$)|\n+)")
EP08_OPENING_FORGET_START_RE = re.compile(r"^forget\s+", re.IGNORECASE)
EP08_OPENING_SPREADSHEET_CLICHE_RE = re.compile(
    r"\b(?:forget\s+spreadsheets|without\s+spreadsheets)\b",
    re.IGNORECASE,
)


def sanitize_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    text = text.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip()


def normalize_for_compare(text: str) -> str:
    text = sanitize_text(text).lower()
    text = re.sub(r"[^\w'\s]|_", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def extract_packaging_keywords(text: str) -> set:
    tokens = normalize_for_compare(text).split()
    return {
        tok for tok in tokens
        if tok not in PACKAGING_STOPWORDS and (len(tok) >= 2 or tok.isdigit())
    }


def detect_episode_number(ep_dir: Path, bible: dict):
    for candidate in (ep_dir.name, str(bible.get("episode_id") or "")):
        match = EPISODE_NUM_RE.search(candidate.strip())
        if match:
            return int(match.group(1))
    return None


def estimate_scene_duration_sec(row: dict, narr: str, pause_ms: str, tts_rate: str) -> float:
    for col in ("duration_sec", "duration_s", "est_duration_s"):
        raw = (row.get(col) or "").strip()
        if raw:
            try:
                val = float(raw)
                if val > 0:
                    return val
            except ValueError:
                pass
    words = len(narr.split()) if narr else 0
    rate_mult = 1.0
    if RATE_RE.match(tts_rate):
        rate_mult = max(0.5, 1.0 + int(tts_rate[:-1]) / 100.0)
    pause_sec = int(pause_ms) / 1000.0 if pause_ms.isdigit() else 0.0
    return (words / (BASE_WORDS_PER_SEC * rate_mult)) + pause_sec


def is_scene_flagged_microcut_or_motion(row: dict, v_type: str, cam: str, v_prompt: str) -> bool:
    if v_type == "motion" or cam == "static_punch":
        return True
    for col in ("micro_cut", "has_micro_cut"):
        if str(row.get(col) or "").strip().lower() in {"true", "1", "yes"}:
            return True
    if MICROCUT_PROMPT_RE.search(v_prompt or ""):
        return True
    return False


def has_motion_or_cut_directive(row: dict, v_type: str, cam: str, v_prompt: str) -> bool:
    if v_type == "motion" or cam != "static":
        return True
    for col in ("micro_cut", "has_micro_cut", "overlay_cut"):
        if str(row.get(col) or "").strip().lower() in {"true", "1", "yes"}:
            return True
    if STATIC_OVERRIDE_PROMPT_RE.search(v_prompt or ""):
        return True
    return False


def _extract_markdown_field_value(raw_value: str) -> str:
    match = BACKTICK_RE.search(raw_value)
    if match:
        return sanitize_text(match.group(1))
    cleaned = re.sub(r"\*\([^)]*\)\*", "", raw_value)
    cleaned = re.sub(r"\([^)]*\b(?:words?|chars?)\b[^)]*\)", "", cleaned, flags=re.IGNORECASE)
    return sanitize_text(cleaned).strip("\"' ")


def parse_upload_pack_pairs(pack_path: Path) -> list:
    pairs = []
    if not pack_path.exists():
        return pairs
    current_label = "youtube_upload_pack.md"
    current_title = ""
    current_thumb = ""
    for line in pack_path.read_text(encoding="utf-8").splitlines():
        rank_m = PACK_RANK_RE.match(line)
        if rank_m:
            if current_title and current_thumb:
                pairs.append((current_label, current_title, current_thumb))
            current_label = f"youtube_upload_pack.md / {sanitize_text(rank_m.group(1))}"
            current_title = ""
            current_thumb = ""
            continue
        title_m = PACK_TITLE_RE.match(line)
        if title_m:
            current_title = _extract_markdown_field_value(title_m.group(1))
            continue
        thumb_m = PACK_THUMB_RE.match(line)
        if thumb_m:
            current_thumb = _extract_markdown_field_value(thumb_m.group(1))
            if current_title and current_thumb:
                pairs.append((current_label, current_title, current_thumb))
                current_title = ""
                current_thumb = ""
    if current_title and current_thumb:
        pairs.append((current_label, current_title, current_thumb))
    return pairs


def collect_optional_packaging_pairs(ep_dir: Path, bible: dict, warnings: list) -> list:
    pairs = []

    def _collect_from_obj(obj, label: str):
        if isinstance(obj, dict):
            thumb = obj.get("thumbnail_text")
            title = obj.get("title") or obj.get("exact_title") or obj.get("youtube_title")
            if thumb is not None and title:
                pairs.append((label, str(title), str(thumb)))
        elif isinstance(obj, list):
            for i, item in enumerate(obj, start=1):
                _collect_from_obj(item, f"{label}[{i}]")

    if "packaging" in bible:
        _collect_from_obj(bible["packaging"], "03_story_bible.json:packaging")
    if "thumbnail_text" in bible:
        top_title = bible.get("packaging_title") or bible.get("youtube_title") or bible.get("title")
        if top_title and bible.get("thumbnail_text") is not None:
            pairs.append(("03_story_bible.json", str(top_title), str(bible["thumbnail_text"])))

    packaging_json = ep_dir / "packaging.json"
    if packaging_json.exists():
        try:
            _collect_from_obj(json.loads(packaging_json.read_text(encoding="utf-8")), "packaging.json")
        except (OSError, json.JSONDecodeError) as exc:
            warnings.append(f"Packaging (packaging.json): could not parse optional file ({exc})")

    pairs.extend(parse_upload_pack_pairs(ep_dir / "youtube_upload_pack.md"))
    return pairs


def collect_optional_packaging_locks(ep_dir: Path, bible: dict) -> list:
    """Collect optional visual-handoff / click-confidence lock dicts if present."""
    locks = []

    def _extract_dict(obj, label: str):
        if isinstance(obj, dict):
            found = {k: obj.get(k) for k in ALL_PACKAGING_LOCK_KEYS if k in obj}
            if found:
                locks.append((label, found))
            for sub_key in ("thumbnail_handoff", "visual_handoff", "packaging"):
                if isinstance(obj.get(sub_key), (dict, list)):
                    _extract_dict(obj[sub_key], f"{label}:{sub_key}")
        elif isinstance(obj, list):
            for i, item in enumerate(obj, start=1):
                _extract_dict(item, f"{label}[{i}]")

    _extract_dict(bible, "03_story_bible.json")

    for lock_fname in ("00_packaging_lock.json", "packaging.json"):
        lock_json = ep_dir / lock_fname
        if lock_json.exists():
            try:
                _extract_dict(json.loads(lock_json.read_text(encoding="utf-8")), lock_fname)
            except (OSError, json.JSONDecodeError):
                pass

    pack_md = ep_dir / "youtube_upload_pack.md"
    if pack_md.exists():
        current_label = "youtube_upload_pack.md"
        current_fields = {}
        for line in pack_md.read_text(encoding="utf-8").splitlines():
            rank_m = PACK_RANK_RE.match(line)
            if rank_m:
                if current_fields:
                    locks.append((current_label, current_fields))
                current_label = f"youtube_upload_pack.md / {sanitize_text(rank_m.group(1))}"
                current_fields = {}
                continue
            for key, pat in PACK_LOCK_FIELD_PATTERNS.items():
                m = pat.match(line)
                if m:
                    current_fields[key] = _extract_markdown_field_value(m.group(1))
                    break
        if current_fields:
            locks.append((current_label, current_fields))
    return locks


def _stringify_lock_value(val) -> str:
    if isinstance(val, list):
        return sanitize_text(" ".join(str(x) for x in val if x is not None))
    if val is None:
        return ""
    return sanitize_text(str(val))


def validate_packaging_metadata(ep_dir: Path, bible: dict, warnings: list) -> None:
    """Optional, non-breaking check for Rule_2_Non_Redundancy (<=3 thumbnail words, no keyword overlap)."""
    for label, raw_title, raw_thumb in collect_optional_packaging_pairs(ep_dir, bible, warnings):
        title = sanitize_text(raw_title)
        thumb = sanitize_text(raw_thumb)
        if not title or thumb.lower() in NO_TEXT_PLACEHOLDERS:
            continue
        thumb_words = thumb.split()
        if len(thumb_words) > PACKAGING_MAX_THUMBNAIL_WORDS:
            warnings.append(
                f"Packaging ({label}): thumbnail text '{thumb}' has {len(thumb_words)} words "
                f"(max {PACKAGING_MAX_THUMBNAIL_WORDS} words per Rule_2_Non_Redundancy)"
            )
        overlap = sorted(extract_packaging_keywords(title) & extract_packaging_keywords(thumb))
        if overlap:
            warnings.append(
                f"Packaging ({label}): thumbnail text '{thumb}' overlaps with title keywords {overlap} "
                "(violates Rule_2_Non_Redundancy)"
            )


def _load_locked_title(ep_dir: Path) -> str:
    lock_path = ep_dir / "00_packaging_lock.json"
    if not lock_path.exists():
        return ""
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return sanitize_text(str(data.get("locked_title") or data.get("title") or ""))
    except (OSError, json.JSONDecodeError):
        pass
    return ""


def parse_thumbnail_prompt_variants(thumb_path: Path) -> tuple:
    """Parse H1 fallback title and A/B/C variant blocks from a thumbnail prompt markdown file."""
    content = thumb_path.read_text(encoding="utf-8")
    lines = content.splitlines()
    h1_title = ""
    raw_sections = []
    current_letter = None
    current_lines = []

    for line in lines:
        if not h1_title:
            h1_m = THUMB_H1_TITLE_RE.match(line)
            if h1_m:
                h1_title = sanitize_text(h1_m.group(1))
        var_m = THUMB_VARIANT_HEADING_RE.match(line)
        if var_m:
            if current_letter is not None:
                raw_sections.append((current_letter, "\n".join(current_lines)))
            current_letter = var_m.group(1).upper()
            current_lines = []
            continue
        if current_letter is not None:
            if re.match(r"^\s*##\s+", line):
                raw_sections.append((current_letter, "\n".join(current_lines)))
                current_letter = None
                current_lines = []
                continue
            current_lines.append(line)

    if current_letter is not None:
        raw_sections.append((current_letter, "\n".join(current_lines)))

    variants = []
    for letter, body in raw_sections:
        code_matches = THUMB_CODE_BLOCK_RE.findall(body)
        prompt_text = code_matches[0].strip() if code_matches else ""
        outside_text = THUMB_CODE_BLOCK_RE.sub("", body)
        target_title = ""
        meta_thumb_text = ""
        for o_line in outside_text.splitlines():
            t_m = THUMB_TARGET_TITLE_RE.match(o_line)
            if t_m and not target_title:
                target_title = _extract_markdown_field_value(t_m.group(1))
                continue
            th_m = THUMB_TEXT_META_RE.match(o_line)
            if th_m and not meta_thumb_text:
                meta_thumb_text = _extract_markdown_field_value(th_m.group(1))
        variants.append({
            "letter": letter,
            "prompt": prompt_text,
            "target_title": target_title,
            "meta_thumb_text": meta_thumb_text,
        })

    return h1_title, variants


def validate_thumbnail_prompts(
    thumb_path: Path,
    ep_dir: Path,
    bible: dict,
    record_issue,
    strict_ep06: bool = False,
) -> int:
    """Validate 06_thumbnail_prompt.md against Google Flow 7-trick architecture. Returns variant count."""
    h1_title, variants = parse_thumbnail_prompt_variants(thumb_path)

    seen_letters = []
    for v in variants:
        letter = v["letter"]
        if letter in seen_letters:
            record_issue(f"Thumbnail Prompts ({thumb_path.name}): duplicate Variant {letter} section")
        else:
            seen_letters.append(letter)

    missing_variants = [v for v in THUMB_REQUIRED_VARIANTS if v not in seen_letters]
    if missing_variants:
        record_issue(
            f"Thumbnail Prompts ({thumb_path.name}): missing required variant(s) {missing_variants} "
            "(must provide all 3 A/B/C variants)"
        )

    pack_titles = [t for _, t, _ in parse_upload_pack_pairs(ep_dir / "youtube_upload_pack.md")]
    locked_title = _load_locked_title(ep_dir)
    bible_title = sanitize_text(
        str(bible.get("packaging_title") or bible.get("youtube_title") or bible.get("title") or "")
    )
    variant_index_map = {"A": 0, "B": 1, "C": 2}

    for v in variants:
        letter = v["letter"]
        prompt_text = v["prompt"]
        prefix = f"Thumbnail Variant {letter}"

        if not prompt_text:
            record_issue(f"{prefix}: missing clean copy-paste prompt code block")
            continue

        # Check 3: Forbidden Midjourney CLI flags & meta-noise inside the clean prompt block
        for flag_label, flag_pat in THUMB_FORBIDDEN_CLI_FLAGS:
            if flag_pat.search(prompt_text):
                record_issue(
                    f"{prefix}: forbidden Midjourney CLI flag '{flag_label}' inside clean prompt block"
                )
        for noise_label, noise_pat in THUMB_FORBIDDEN_META_NOISE:
            if noise_pat.search(prompt_text):
                record_issue(
                    f"{prefix}: forbidden meta-noise ('{noise_label}') inside clean prompt block"
                )

        # Policy safety check on thumbnail prompt
        for term in find_policy_matches(prompt_text):
            record_issue(
                f"{prefix}: policy trigger word '{term}' inside thumbnail prompt — "
                "rewrite using PG-13 cartoon/explainer metaphors"
            )

        # Split prompt before/after Avoid: so positive checks cannot falsely match inside Avoid:
        avoid_m = THUMB_AVOID_RE.search(prompt_text)
        if avoid_m:
            positive_part = prompt_text[:avoid_m.start()].strip()
            avoid_body = sanitize_text(avoid_m.group(1)).strip(" .")
            avoid_items = [item.strip() for item in re.split(r"[,;]+", avoid_body) if item.strip()]
            if len(avoid_items) < 3 or len(avoid_body.split()) < 4:
                record_issue(
                    f"{prefix}: 'Avoid:' clause is too sparse ('{avoid_body}') — "
                    "include multiple opposite-word negatives"
                )
        else:
            positive_part = prompt_text
            record_issue(
                f"{prefix}: missing 'Avoid:' clause with opposite-word negatives (Trick 5)"
            )

        if strict_ep06:
            for label, matched in find_forbidden_skin_tones(prompt_text):
                record_issue(
                    f"{prefix}: forbidden skin-tone wording '{matched}' ({label}) — "
                    "ep06+ mandates pure white skin for ALL human characters"
                )
            if THUMB_STYLE_STICK_RE.search(positive_part) and not EP06_PURE_WHITE_SKIN_RE.search(positive_part):
                record_issue(
                    f"{prefix}: ep06+ thumbnail prompt is missing the pure-white-skin invariant "
                    "(include 'pure white round head and pure white skin')"
                )

        # Check 4: Key 7-Trick cues + word count (50-135 words)
        if not (THUMB_STYLE_2D_RE.search(positive_part) and THUMB_STYLE_STICK_RE.search(positive_part)):
            record_issue(
                f"{prefix}: missing 2D stick-figure style lock ('2D' + 'stick-figure'/'stickman') (Trick 6)"
            )
        if not THUMB_SPATIAL_ZONE_RE.search(positive_part):
            record_issue(
                f"{prefix}: missing explicit spatial zone cue ('left'/'right'/'foreground') (Trick 2)"
            )
        if not THUMB_BG_CONTRAST_RE.search(positive_part):
            record_issue(
                f"{prefix}: missing background desaturation/contrast cue "
                "('desaturated'/'muted'/'high-contrast'/'rim lighting') (Trick 3)"
            )
        if not THUMB_CAMERA_ANGLE_RE.search(positive_part):
            record_issue(
                f"{prefix}: missing psychological camera angle cue "
                "('low-angle'/'high-angle'/'eye-level'/'close-up') (Trick 4)"
            )

        word_count = len(prompt_text.split())
        if word_count < THUMB_MIN_WORDS or word_count > THUMB_MAX_WORDS:
            record_issue(
                f"{prefix}: prompt length is {word_count} words "
                f"(required {THUMB_MIN_WORDS}-{THUMB_MAX_WORDS} words; target 60-115) (Trick 6)"
            )

        # Check 2: On-thumbnail text <= 3 words and zero video title duplication
        candidate_texts = []
        seen_norm_texts = set()
        raw_candidates = []
        if v["meta_thumb_text"]:
            raw_candidates.append(v["meta_thumb_text"])
        raw_candidates.extend(THUMB_QUOTED_TEXT_RE.findall(positive_part))

        for raw_txt in raw_candidates:
            cleaned_txt = sanitize_text(raw_txt).strip("\"' ")
            if not cleaned_txt or cleaned_txt.lower() in NO_TEXT_PLACEHOLDERS:
                continue
            norm_txt = normalize_for_compare(cleaned_txt)
            if norm_txt and norm_txt not in seen_norm_texts:
                seen_norm_texts.add(norm_txt)
                candidate_texts.append(cleaned_txt)

        paired_titles = []
        if v["target_title"]:
            paired_titles.append(v["target_title"])
        idx = variant_index_map.get(letter, -1)
        if not paired_titles and 0 <= idx < len(pack_titles):
            paired_titles.append(pack_titles[idx])
        if letter == "A" and locked_title and locked_title not in paired_titles:
            paired_titles.append(locked_title)
        if not paired_titles:
            fallback_title = locked_title or bible_title or h1_title
            if fallback_title:
                paired_titles.append(fallback_title)

        for thumb_txt in candidate_texts:
            thumb_words = thumb_txt.split()
            if len(thumb_words) > PACKAGING_MAX_THUMBNAIL_WORDS:
                record_issue(
                    f"{prefix}: on-thumbnail text '{thumb_txt}' has {len(thumb_words)} words "
                    f"(max {PACKAGING_MAX_THUMBNAIL_WORDS} words)"
                )
            norm_thumb = normalize_for_compare(thumb_txt)
            thumb_kws = extract_packaging_keywords(thumb_txt)
            for title in paired_titles:
                norm_title = normalize_for_compare(title)
                overlap = sorted(extract_packaging_keywords(title) & thumb_kws)
                if overlap:
                    record_issue(
                        f"{prefix}: on-thumbnail text '{thumb_txt}' duplicates title '{title}' "
                        f"via overlapping keywords {overlap}"
                    )
                    break
                if len(norm_thumb) >= 4 and norm_thumb in norm_title:
                    record_issue(
                        f"{prefix}: on-thumbnail text '{thumb_txt}' duplicates substring of title '{title}'"
                    )
                    break

    return len(variants)


def validate_packaging_lock_file(ep_dir: Path, record_issue) -> None:
    """Validate mandatory Stage 1 packaging lock file (00_packaging_lock.json) and required fields."""
    lock_path = ep_dir / "00_packaging_lock.json"
    if not lock_path.exists():
        record_issue(
            "00_packaging_lock.json: missing required Stage 1 packaging lock file "
            "(lock Title + Thumbnail contract before scripting)"
        )
        return
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        record_issue(f"00_packaging_lock.json: invalid JSON ({exc})")
        return
    if not isinstance(data, dict):
        record_issue("00_packaging_lock.json: expected top-level JSON object")
        return

    missing_or_empty = []
    for key in REQUIRED_PACKAGING_LOCK_KEYS:
        val = _stringify_lock_value(data.get(key))
        if not val or val.lower() in EMPTY_FIELD_PLACEHOLDERS:
            missing_or_empty.append(key)
    if missing_or_empty:
        record_issue(
            f"00_packaging_lock.json: missing or empty required field(s) {missing_or_empty}"
        )


def load_global_cast(warnings: list = None) -> dict:
    """Load config/character_cast.json if present and index entries by uppercase @CHAR_REF handle and aliases."""
    candidates = [GLOBAL_CAST_PATH, Path.cwd() / "config" / "character_cast.json"]
    cast_path = next((p for p in candidates if p.exists()), None)
    if cast_path is None:
        return {}
    try:
        data = json.loads(cast_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        if warnings is not None:
            warnings.append(f"Global Cast ({cast_path.name}): could not parse file ({exc})")
        return {}
    if not isinstance(data, dict):
        return {}
    by_handle = {}
    chars = data.get("characters")
    entries = []
    if isinstance(chars, list):
        entries = [entry for entry in chars if isinstance(entry, dict)]
    elif isinstance(chars, dict):
        entries = [entry for entry in chars.values() if isinstance(entry, dict)]
    for entry in entries:
        handle = sanitize_text(str(entry.get("handle") or entry.get("character_ref_handle") or ""))
        if handle:
            by_handle[handle.upper()] = entry
        for alias in entry.get("aliases") or []:
            alias_str = sanitize_text(str(alias or ""))
            if alias_str:
                by_handle[alias_str.upper()] = entry
    return by_handle


def load_global_blueprints(warnings: list = None) -> dict:
    """Load global style/anatomy blueprint handles (e.g. npc_rule -> @CHAR_REF_BG) from config/character_cast.json."""
    candidates = [GLOBAL_CAST_PATH, Path.cwd() / "config" / "character_cast.json"]
    cast_path = next((p for p in candidates if p.exists()), None)
    if cast_path is None:
        return {}
    try:
        data = json.loads(cast_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        if warnings is not None:
            warnings.append(f"Global Blueprints ({cast_path.name}): could not parse file ({exc})")
        return {}
    if not isinstance(data, dict):
        return {}
    blueprints = {}
    npc_rule = data.get("npc_rule")
    if isinstance(npc_rule, dict):
        handle = sanitize_text(
            str(npc_rule.get("handle") or npc_rule.get("character_ref_handle") or "")
        )
        if handle and CHAR_REF_TOKEN_RE.fullmatch(handle):
            blueprints[handle.upper()] = npc_rule
    return blueprints


def blueprint_grid_suffix(handle: str) -> str:
    """Derive Grid 00 suffix from a blueprint handle (e.g. '@CHAR_REF_BG' -> 'BG')."""
    if "_" in handle:
        suffix = handle.rsplit("_", 1)[-1].upper()
        if suffix.isalnum():
            return suffix
    return "BG"


def iter_secondary_characters(bible: dict) -> list:
    """Extract (key, entry_dict) pairs from 03_story_bible.json['secondary_characters']."""
    sec_raw = bible.get("secondary_characters")
    sec_entries = []
    if isinstance(sec_raw, dict):
        for key, val in sec_raw.items():
            if isinstance(val, dict):
                sec_entries.append((str(key), val))
    elif isinstance(sec_raw, list):
        for idx, val in enumerate(sec_raw, start=1):
            if isinstance(val, dict):
                key = str(val.get("id") or val.get("name") or f"item_{idx}")
                sec_entries.append((key, val))
    return sec_entries


def resolve_character_ref_prompt(obj: dict, handle: str, global_cast: dict) -> tuple:
    """Resolve Reference Sheet prompt from 03_story_bible.json or config/character_cast.json.

    Returns (prompt_text, source) where source is 'bible', 'global_cast', or ''.
    """
    if isinstance(obj, dict):
        for field in REF_PROMPT_FIELDS:
            raw = sanitize_text(str(obj.get(field) or ""))
            if raw and raw.lower() not in EMPTY_FIELD_PLACEHOLDERS:
                return raw, "bible"
    if handle and global_cast:
        cast_entry = global_cast.get(handle.upper())
        if isinstance(cast_entry, dict):
            for field in REF_PROMPT_FIELDS:
                raw = sanitize_text(str(cast_entry.get(field) or ""))
                if raw and raw.lower() not in EMPTY_FIELD_PLACEHOLDERS:
                    return raw, "global_cast"
    return "", ""


def secondary_grid_suffix(index_1based: int) -> str:
    """Map 1->'B', 2->'C', ..., 25->'Z', 26->'AA', etc. for Grid 00B, Grid 00C, ..."""
    n = index_1based + 1  # 1-based where 1='A', 2='B'
    letters = []
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(ord("A") + rem))
    return "".join(reversed(letters))


def format_ref_sheet_prompt_lines(prompt_text: str, missing_placeholder: str) -> list:
    """Format a Reference Sheet prompt with exactly one trailing PG Safety footer."""
    if not prompt_text:
        return [missing_placeholder, "", SAFETY_FOOTER]
    safety_m = re.search(r"\bSafety\s*:\s*(.+)$", prompt_text, re.IGNORECASE | re.DOTALL)
    if safety_m:
        body = prompt_text[:safety_m.start()].strip()
        safety_line = "Safety: " + sanitize_text(safety_m.group(1))
        return [body, "", safety_line]
    return [prompt_text, "", SAFETY_FOOTER]


def build_grid_00_blocks(
    bible: dict,
    ref_handle: str,
    char_sheet_prompt: str,
    global_cast: dict,
    global_blueprints: dict = None,
    used_blueprint_handles: list = None,
) -> list:
    """Build Grid 00 (protagonist) + Grid 00B, 00C, ... (declared secondary cast) + optional Grid 00BG blueprint."""
    blocks = []

    protag_lines = [
        f"## Grid 00 — Character Reference Sheet (Generate ONCE & upload to Flow as {ref_handle})",
        "```text",
        *format_ref_sheet_prompt_lines(
            char_sheet_prompt,
            "[MISSING character_sheet_prompt in 03_story_bible.json or config/character_cast.json]",
        ),
        "```",
        "",
    ]
    blocks.append("\n".join(protag_lines))

    for idx, (key, obj) in enumerate(iter_secondary_characters(bible), start=1):
        suffix = secondary_grid_suffix(idx)
        sec_handle = sanitize_text(
            str(obj.get("character_ref_handle") or obj.get("ref_handle") or obj.get("handle") or "")
        )
        cast_entry = global_cast.get(sec_handle.upper()) if sec_handle and global_cast else None
        disp_name = (
            sanitize_text(str(obj.get("name") or ""))
            or (sanitize_text(str(cast_entry.get("name") or "")) if isinstance(cast_entry, dict) else "")
            or key
        )
        sec_prompt, _src = resolve_character_ref_prompt(obj, sec_handle, global_cast)
        if sec_handle:
            header = (
                f"## Grid 00{suffix} — Character Reference Sheet: {disp_name} "
                f"(Generate ONCE & upload to Flow as {sec_handle})"
            )
            missing_msg = (
                f"[MISSING reference_sheet_prompt for {disp_name} ({sec_handle}) "
                "in 03_story_bible.json or config/character_cast.json]"
            )
        else:
            header = f"## Grid 00{suffix} — Character Reference Sheet: {disp_name}"
            missing_msg = (
                f"[MISSING reference_sheet_prompt for {disp_name} ({key}) "
                "in 03_story_bible.json or config/character_cast.json]"
            )
        sec_lines = [
            header,
            "```text",
            *format_ref_sheet_prompt_lines(sec_prompt, missing_msg),
            "```",
            "",
        ]
        blocks.append("\n".join(sec_lines))

    for bp_handle in (used_blueprint_handles or []):
        bp_meta = (
            (global_blueprints or {}).get(bp_handle.upper())
            or (global_blueprints or {}).get(bp_handle)
            or {}
        )
        bp_suffix = blueprint_grid_suffix(bp_handle)
        bp_prompt, _src = resolve_character_ref_prompt(bp_meta, bp_handle, global_blueprints or {})
        header = (
            f"## Grid 00{bp_suffix} — Background/One-Off Character Blueprint "
            f"(Upload to Flow as {bp_handle})"
        )
        missing_msg = (
            f"[MISSING reference_sheet_prompt for {bp_handle} in config/character_cast.json]"
        )
        bp_lines = [
            header,
            "```text",
            *format_ref_sheet_prompt_lines(bp_prompt, missing_msg),
            "```",
            "",
        ]
        blocks.append("\n".join(bp_lines))

    return blocks


def validate_character_refs(
    bible: dict,
    rows: list,
    ref_handle: str,
    char_cols: list,
    errors: list,
    record_char_issue,
    global_cast: dict = None,
    global_blueprints: dict = None,
) -> None:
    """Validate named/secondary character @CHAR_REF locks, aliases, resolvable ref prompts, and cross-scene consistency."""
    sec_entries = iter_secondary_characters(bible)

    handle_to_meta = {}
    alias_to_canonical = {}
    key_to_handle = {}
    name_to_handle = {}
    seen_cast_ids = {}
    unhandled_entries = []

    for key, obj in sec_entries:
        raw_handle = sanitize_text(
            str(obj.get("character_ref_handle") or obj.get("ref_handle") or obj.get("handle") or "")
        )
        cast_entry = global_cast.get(raw_handle.upper()) if raw_handle and global_cast else None
        char_name = (
            sanitize_text(str(obj.get("name") or ""))
            or (sanitize_text(str(cast_entry.get("name") or "")) if isinstance(cast_entry, dict) else "")
        )
        recurring = bool(obj.get("recurring") is True)
        if raw_handle:
            raw_up = raw_handle.upper()
            cast_id = (
                sanitize_text(str(cast_entry.get("id") or "")).lower()
                if isinstance(cast_entry, dict)
                else ""
            )
            if not CHAR_REF_TOKEN_RE.fullmatch(raw_handle):
                errors.append(
                    f"03_story_bible.json (secondary_characters.{key}): invalid character_ref_handle "
                    f"'{raw_handle}' (expected '@CHAR_REF_<ID>')"
                )
            elif raw_up == ref_handle.upper() or raw_up in alias_to_canonical:
                errors.append(
                    f"03_story_bible.json (secondary_characters.{key}): duplicate character_ref_handle '{raw_handle}'"
                )
            elif cast_id and cast_id in seen_cast_ids:
                prev_key, prev_handle = seen_cast_ids[cast_id]
                errors.append(
                    f"03_story_bible.json (secondary_characters.{key}): duplicate character '{char_name or cast_id}' "
                    f"via alias handle '{raw_handle}' (already declared under secondary_characters.{prev_key} as '{prev_handle}')"
                )
            else:
                entry_handles_upper = {raw_up}
                if isinstance(cast_entry, dict):
                    canon_h = sanitize_text(str(cast_entry.get("handle") or ""))
                    if canon_h:
                        entry_handles_upper.add(canon_h.upper())
                    for ah in cast_entry.get("aliases") or []:
                        ah_s = sanitize_text(str(ah or ""))
                        if ah_s:
                            entry_handles_upper.add(ah_s.upper())
                if cast_id:
                    seen_cast_ids[cast_id] = (key, raw_handle)

                match_names = []
                seen_nm_low = set()
                candidate_names = [char_name]
                if isinstance(cast_entry, dict):
                    candidate_names.append(sanitize_text(str(cast_entry.get("name") or "")))
                    for na in cast_entry.get("name_aliases") or []:
                        candidate_names.append(sanitize_text(str(na or "")))
                for nm in candidate_names:
                    if nm and nm.lower() not in seen_nm_low:
                        seen_nm_low.add(nm.lower())
                        match_names.append(nm)

                handle_to_meta[raw_handle] = {
                    "key": key,
                    "name": char_name,
                    "names": match_names,
                    "handles_upper": entry_handles_upper,
                }
                for h_up in entry_handles_upper:
                    alias_to_canonical[h_up] = raw_handle
                key_to_handle[key.lower()] = raw_handle
                for nm in match_names:
                    name_to_handle[nm.lower()] = raw_handle
        else:
            unhandled_entries.append((key, char_name, recurring))

        sec_prompt, _src = resolve_character_ref_prompt(obj, raw_handle, global_cast or {})
        if not sec_prompt:
            label = f"'{char_name}' ({key})" if char_name else f"'{key}'"
            handle_hint = f" / handle '{raw_handle}'" if raw_handle else ""
            record_char_issue(
                f"03_story_bible.json (secondary_characters.{key}): missing resolvable 'reference_sheet_prompt' "
                f"for {label}{handle_hint} (add prompt in 03_story_bible.json or use a handle from config/character_cast.json)"
            )

    blueprint_handles = {
        sanitize_text(str(meta.get("handle") or h))
        for h, meta in (global_blueprints or {}).items()
        if sanitize_text(str(meta.get("handle") or h))
    }
    blueprint_handles_upper = {h.upper() for h in blueprint_handles}
    valid_handles_upper = {ref_handle.upper()} | set(alias_to_canonical.keys()) | blueprint_handles_upper
    unhandled_counts = {key: 0 for key, _, _ in unhandled_entries}

    for s_num, row, _has_mc, _v_type in rows:
        v_prompt = row.get("visual_prompt", "")
        narr = row.get("narration_part", "")
        prompt_handles = set(CHAR_REF_TOKEN_RE.findall(v_prompt))
        prompt_handles_upper = {tok.upper() for tok in prompt_handles}

        for tok in sorted(prompt_handles):
            if tok.upper() not in valid_handles_upper:
                errors.append(
                    f"Scene {s_num}: undeclared character ref '{tok}' in visual_prompt — "
                    "lock it in 03_story_bible.json"
                )

        for handle, meta in handle_to_meta.items():
            matched_name = None
            for nm in meta["names"]:
                if re.search(rf"(?:^|(?<!\w)){re.escape(nm)}(?=\W|$)", v_prompt, re.IGNORECASE):
                    matched_name = nm
                    break
            if matched_name and not (prompt_handles_upper & meta["handles_upper"]):
                errors.append(
                    f"Scene {s_num}: named secondary character '{matched_name}' appears in visual_prompt "
                    f"without locked handle '{handle}'"
                )

        # If CSV tracks secondary/named characters via optional columns, enforce bidirectional sync
        if char_cols:
            listed_tokens = []
            for col in char_cols:
                raw_val = sanitize_text(str(row.get(col) or ""))
                if not raw_val or raw_val.lower() in EMPTY_FIELD_PLACEHOLDERS:
                    continue
                for part in re.split(r"[,;|]+", raw_val):
                    tok = part.strip()
                    if tok and tok.lower() not in EMPTY_FIELD_PLACEHOLDERS:
                        listed_tokens.append(tok)

            expected_sec_handles = set()
            for tok in listed_tokens:
                if tok.startswith("@CHAR_REF"):
                    tok_up = tok.upper()
                    if tok_up not in valid_handles_upper:
                        errors.append(
                            f"Scene {s_num}: CSV character ref '{tok}' is not declared in 03_story_bible.json"
                        )
                    elif tok_up != ref_handle.upper() and tok_up not in blueprint_handles_upper:
                        expected_sec_handles.add(alias_to_canonical.get(tok_up, tok))
                elif tok.lower() in key_to_handle:
                    expected_sec_handles.add(key_to_handle[tok.lower()])
                elif tok.lower() in name_to_handle:
                    expected_sec_handles.add(name_to_handle[tok.lower()])
                elif tok in unhandled_counts:
                    unhandled_counts[tok] += 1
                else:
                    matched_key = next((k for k in unhandled_counts if k.lower() == tok.lower()), None)
                    if matched_key is not None:
                        unhandled_counts[matched_key] += 1
                    else:
                        errors.append(
                            f"Scene {s_num}: CSV character reference '{tok}' is not defined in 03_story_bible.json"
                        )

            prompt_canon_sec = {
                alias_to_canonical[p_up]
                for p_up in prompt_handles_upper
                if p_up in alias_to_canonical
            }
            for exp_h in sorted(expected_sec_handles):
                if exp_h not in prompt_canon_sec:
                    errors.append(
                        f"Scene {s_num}: CSV lists character ref '{exp_h}' but it is missing from visual_prompt"
                    )
            for p_h in sorted(prompt_canon_sec):
                if p_h not in expected_sec_handles:
                    errors.append(
                        f"Scene {s_num}: visual_prompt uses '{p_h}' but it is missing from CSV character column(s) {char_cols}"
                    )

        for key, c_name, _recurring in unhandled_entries:
            if c_name and (
                re.search(rf"\b{re.escape(c_name)}\b", v_prompt, re.IGNORECASE)
                or re.search(rf"\b{re.escape(c_name)}\b", narr, re.IGNORECASE)
            ):
                unhandled_counts[key] += 1

    for key, c_name, recurring in unhandled_entries:
        seen_n = unhandled_counts[key]
        if recurring or seen_n >= 2:
            label = f"'{c_name}' ({key})" if c_name else f"'{key}'"
            record_char_issue(
                f"03_story_bible.json (secondary_characters.{key}): recurring/named character {label} "
                f"(scenes={seen_n}) is missing a locked 'character_ref_handle' (e.g. '@CHAR_REF_<ID>')"
            )


def build_ep06_cast_allowlist(global_cast: dict) -> tuple:
    """Return (active_handles, handle_to_allowed_names, legacy_handles, legacy_names) for ep06+."""
    active_handles = set()
    handle_to_names = {}
    legacy_handles = set()
    legacy_names = set()

    for handle_upper, entry in (global_cast or {}).items():
        if not isinstance(entry, dict):
            continue
        names = set()
        raw_name = sanitize_text(str(entry.get("name") or "")).lower()
        if raw_name:
            names.add(raw_name)
        for alias_name in entry.get("name_aliases") or []:
            cleaned_alias = sanitize_text(str(alias_name or "")).lower()
            if cleaned_alias:
                names.add(cleaned_alias)

        is_legacy = (
            str(entry.get("status") or "").strip().lower() == "legacy_only"
            or entry.get("active_ep06_plus") is False
        )
        if is_legacy:
            legacy_handles.add(handle_upper)
            legacy_names.update(names)
        elif entry.get("active_ep06_plus") is True:
            active_handles.add(handle_upper)
            handle_to_names[handle_upper] = names

    if not active_handles:
        active_handles = set(EP06_FALLBACK_ACTIVE_CAST.keys())
        handle_to_names = {k: set(v) for k, v in EP06_FALLBACK_ACTIVE_CAST.items()}
        legacy_handles = set(EP06_FALLBACK_LEGACY_HANDLES)
        legacy_names = set(EP06_FALLBACK_LEGACY_NAMES)

    return active_handles, handle_to_names, legacy_handles, legacy_names


def _parse_optional_bool(raw) -> bool | None:
    val = sanitize_text(str(raw or "")).lower()
    if val in {"true", "1", "yes"}:
        return True
    if val in {"false", "0", "no"}:
        return False
    return None


def detect_unnamed_human_mentions(v_prompt: str, named_cast_handles_upper: set) -> list:
    """Detect unnamed/background human cues in a static visual_prompt while avoiding empty-object/verb/appositive false positives."""
    if not v_prompt:
        return []
    # Strip verb uses of 'peers' and locked-cast appositive descriptors before stripping @CHAR_REF tokens
    scan = EP06_PEERS_VERB_RE.sub(" ", v_prompt)
    scan = EP06_CAST_APPOSITIVE_RE.sub(" ", scan)
    scan = CHAR_REF_TOKEN_RE.sub(" ", scan)
    if "@CHAR_REF_GRANT" in named_cast_handles_upper or "@CHAR_REF_DOCTOR_GRANT" in named_cast_handles_upper:
        scan = re.sub(r"\b(?:doctor|dr\.?)\s+grant\b", " ", scan, flags=re.IGNORECASE)
    if "@CHAR_REF_DEALER" in named_cast_handles_upper:
        scan = re.sub(r"\bdealer\b", " ", scan, flags=re.IGNORECASE)
    if "@CHAR_REF" in named_cast_handles_upper:
        scan = re.sub(r"\b(?:host|narrator)\b", " ", scan, flags=re.IGNORECASE)
    if len(named_cast_handles_upper) >= 2:
        scan = re.sub(r"\btwo[-\s]?stickm[ae]n\b|\btwo\s+stick[-\s]?figures?\b", " ", scan, flags=re.IGNORECASE)

    scan = EP06_NEGATED_HUMANS_RE.sub(" ", scan)
    scan = EP06_OBJECT_COMPOUND_RE.sub(" ", scan)
    scan = EP06_ICON_METAPHOR_RE.sub(" ", scan)
    scan = EP06_NON_HUMAN_CROWD_RE.sub(" ", scan)

    seen = []
    for m in EP06_UNNAMED_HUMAN_RE.finditer(scan):
        tok = sanitize_text(m.group(0)).lower()
        if tok and tok not in seen:
            seen.append(tok)
    return seen


def find_forbidden_skin_tones(text: str) -> list:
    """Detect positive realistic/non-white skin-tone terms outside explicit negation clauses."""
    if not text:
        return []
    cleaned = SAFETY_FOOTER_RE.sub(" ", text)
    cleaned = EP06_SKIN_NEGATION_CLAUSE_RE.sub(" ", cleaned)
    hits = []
    for label, pat in EP06_FORBIDDEN_SKIN_TONE_PATTERNS:
        for m in pat.finditer(cleaned):
            matched = sanitize_text(m.group(0))
            if matched:
                hits.append((label, matched))
    return hits


def scan_bible_skin_tones(obj, path: str = "") -> list:
    """Recursively scan 03_story_bible.json for forbidden positive realistic/non-white skin-tone wording."""
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            sub_path = f"{path}.{k}" if path else str(k)
            hits.extend(scan_bible_skin_tones(v, sub_path))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(scan_bible_skin_tones(v, f"{path}[{i}]"))
    elif isinstance(obj, str):
        for label, matched in find_forbidden_skin_tones(obj):
            hits.append((path, label, matched))
    return hits


def validate_ep06_rules(
    bible: dict,
    rows: list,
    ref_handle: str,
    char_cols: list,
    bg_cols: list,
    global_cast: dict,
    blueprint_handles: set,
    errors: list,
    warnings: list,
) -> None:
    """Enforce ep06+ locked 9-character cast allowlist, mandatory @CHAR_REF_BG for unnamed humans, and pure white skin invariant."""
    active_handles, handle_to_names, legacy_handles, legacy_names = build_ep06_cast_allowlist(global_cast)
    blueprint_handles_upper = {h.upper() for h in (blueprint_handles or {"@CHAR_REF_BG"})}
    allowed_all_handles = active_handles | blueprint_handles_upper

    all_allowed_names = set()
    for n_set in handle_to_names.values():
        all_allowed_names.update(n_set)
    # Include single-token name parts of allowed multi-word names (e.g. 'doctor', 'grant')
    for n in list(all_allowed_names):
        for part in n.split():
            if len(part) >= 2:
                all_allowed_names.add(part)
    safe_non_names = EP06_NON_NAME_WORDS | all_allowed_names

    # 1A. Cast Allowlist on 03_story_bible.json
    if ref_handle.upper() != "@CHAR_REF":
        errors.append(
            f"03_story_bible.json: ep06+ protagonist character_ref_handle must be '@CHAR_REF' (got '{ref_handle}')"
        )

    declared_active_handles = set()
    for key, obj in iter_secondary_characters(bible):
        raw_handle = sanitize_text(
            str(obj.get("character_ref_handle") or obj.get("ref_handle") or obj.get("handle") or "")
        )
        raw_name = sanitize_text(str(obj.get("name") or ""))
        handle_up = raw_handle.upper()
        if not handle_up:
            errors.append(
                f"03_story_bible.json (secondary_characters.{key}): ep06+ cast is hard-locked to the 9 active "
                f"characters in config/character_cast.json — missing allowed character_ref_handle for '{raw_name or key}'"
            )
            continue
        if handle_up in legacy_handles:
            errors.append(
                f"03_story_bible.json (secondary_characters.{key}): '{raw_handle}' is legacy_only (ep01-ep05) "
                "and disallowed in ep06+"
            )
            continue
        if handle_up not in active_handles:
            errors.append(
                f"03_story_bible.json (secondary_characters.{key}): unlisted character handle '{raw_handle}' — "
                "ep06+ allows ONLY the 9 locked global cast handles in config/character_cast.json"
            )
            continue
        declared_active_handles.add(handle_up)
        expected_names = handle_to_names.get(handle_up, set())
        if raw_name and expected_names and raw_name.lower() not in expected_names:
            errors.append(
                f"03_story_bible.json (secondary_characters.{key}): character name '{raw_name}' does not match "
                f"locked ep06+ handle '{raw_handle}' (expected one of {sorted(expected_names)})"
            )

    if "@CHAR_REF_CLAIRE" in declared_active_handles and "@CHAR_REF_CLARA" in declared_active_handles:
        warnings.append(
            "03_story_bible.json: both Claire (@CHAR_REF_CLAIRE) and Clara (@CHAR_REF_CLARA) are cast — "
            "avoid pairing both in the same episode unless strictly needed to prevent name/tag confusion"
        )

    cont_state = bible.get("continuity_state")
    if isinstance(cont_state, dict):
        named_list = cont_state.get("named_cast_handles")
        if isinstance(named_list, list):
            for h in named_list:
                h_str = sanitize_text(str(h or ""))
                if h_str and h_str.upper() not in active_handles:
                    errors.append(
                        f"03_story_bible.json (continuity_state.named_cast_handles): disallowed handle '{h_str}' "
                        "(ep06+ allows ONLY the 9 locked global cast handles)"
                    )

    # 3A. Pure White Skin Invariant on 03_story_bible.json
    style_lock_raw = sanitize_text(str(bible.get("style_lock") or ""))
    if not EP06_PURE_WHITE_SKIN_RE.search(style_lock_raw):
        errors.append(
            "03_story_bible.json (style_lock): ep06+ requires explicit pure-white-skin invariant "
            "(include 'pure white round head and pure white skin')"
        )
    for field_path, label, matched in scan_bible_skin_tones(bible):
        errors.append(
            f"03_story_bible.json ({field_path}): forbidden skin-tone wording '{matched}' ({label}) — "
            "ep06+ mandates pure white skin for ALL human characters"
        )

    # Per-scene checks across 04_scenes.csv
    for s_num, row, has_mc, v_type in rows:
        v_prompt = row.get("visual_prompt", "")
        narr = row.get("narration_part", "")
        prompt_handles_upper = {tok.upper() for tok in CHAR_REF_TOKEN_RE.findall(v_prompt)}
        cast_handles_upper = {h for h in prompt_handles_upper if h not in blueprint_handles_upper}

        # 1B. Disallowed handles in visual_prompt or CSV character columns
        for h_up in sorted(prompt_handles_upper):
            if h_up in legacy_handles:
                errors.append(
                    f"Scene {s_num}: legacy_only handle '{h_up}' is disallowed in ep06+"
                )
            elif h_up not in allowed_all_handles:
                errors.append(
                    f"Scene {s_num}: unlisted character handle '{h_up}' in visual_prompt — "
                    "ep06+ allows ONLY the 9 locked cast handles + '@CHAR_REF_BG'"
                )

        csv_lists_bg = False
        for col in char_cols:
            raw_val = sanitize_text(str(row.get(col) or ""))
            if not raw_val or raw_val.lower() in EMPTY_FIELD_PLACEHOLDERS:
                continue
            for part in re.split(r"[,;|]+", raw_val):
                tok = part.strip()
                if not tok or tok.lower() in EMPTY_FIELD_PLACEHOLDERS:
                    continue
                if tok.upper() in blueprint_handles_upper:
                    csv_lists_bg = True
                elif tok.upper().startswith("@CHAR_REF") and tok.upper() not in allowed_all_handles:
                    errors.append(
                        f"Scene {s_num}: disallowed CSV character handle '{tok}' in column '{col}' (ep06+ cast lock)"
                    )

        # 1C. Legacy-only character names (e.g. Marcus) and inline invented named characters
        for leg_name in sorted(legacy_names):
            if re.search(rf"\b{re.escape(leg_name)}\b", v_prompt, re.IGNORECASE) or re.search(
                rf"\b{re.escape(leg_name)}\b", narr, re.IGNORECASE
            ):
                errors.append(
                    f"Scene {s_num}: legacy_only character name '{leg_name.title()}' is retired and disallowed in ep06+"
                )

        reported_unlisted = set()
        for field_label, text_val in (("visual_prompt", v_prompt), ("narration_part", narr)):
            for pat in (EP06_NAMED_CHAR_RE, EP06_MEET_CHAR_RE):
                for m in pat.finditer(text_val):
                    cand = m.group(1)
                    if cand.lower() not in safe_non_names and (field_label, cand.lower()) not in reported_unlisted:
                        reported_unlisted.add((field_label, cand.lower()))
                        errors.append(
                            f"Scene {s_num}: unlisted named character '{cand}' detected in {field_label} — "
                            "ep06+ cast is hard-locked to the 9 active characters in config/character_cast.json"
                        )
        for m in EP06_VP_SUBJECT_CHAR_RE.finditer(v_prompt):
            cand = m.group(1)
            if cand.lower() not in safe_non_names and ("visual_prompt", cand.lower()) not in reported_unlisted:
                reported_unlisted.add(("visual_prompt", cand.lower()))
                errors.append(
                    f"Scene {s_num}: unlisted named character '{cand}' detected in visual_prompt — "
                    "ep06+ cast is hard-locked to the 9 active characters in config/character_cast.json"
                )
        for m in EP06_NARR_SUBJECT_CHAR_RE.finditer(narr):
            cand = m.group(1)
            if cand.lower() not in safe_non_names and ("narration_part", cand.lower()) not in reported_unlisted:
                reported_unlisted.add(("narration_part", cand.lower()))
                errors.append(
                    f"Scene {s_num}: unlisted named character '{cand}' detected in narration_part — "
                    "ep06+ cast is hard-locked to the 9 active characters in config/character_cast.json"
                )

        if v_type not in STATIC_VISUAL_TYPES:
            continue

        # 2. Mandatory @CHAR_REF_BG for unnamed/background humans (static scenes only)
        explicit_bg = None
        for col in bg_cols:
            parsed = _parse_optional_bool(row.get(col))
            if parsed is not None:
                explicit_bg = parsed
                break
        if explicit_bg is None and csv_lists_bg:
            explicit_bg = True

        has_bg_prompt = bool(prompt_handles_upper & blueprint_handles_upper)
        unnamed_hits = detect_unnamed_human_mentions(v_prompt, cast_handles_upper)

        if explicit_bg is True and not has_bg_prompt:
            errors.append(
                f"Scene {s_num}: structured CSV metadata indicates unnamed/background humans, "
                "but mandatory '@CHAR_REF_BG' is missing from visual_prompt (ep06+)"
            )
        elif explicit_bg is False and has_bg_prompt:
            errors.append(
                f"Scene {s_num}: structured CSV metadata sets background/unnamed humans to false, "
                "but '@CHAR_REF_BG' appears in visual_prompt (ep06+)"
            )
        elif unnamed_hits and not has_bg_prompt:
            errors.append(
                f"Scene {s_num}: unnamed/background human cue(s) {unnamed_hits[:4]} detected in visual_prompt "
                "without mandatory '@CHAR_REF_BG' (ep06+)"
            )
        elif has_bg_prompt and explicit_bg is None and not unnamed_hits:
            warnings.append(
                f"Scene {s_num}: '@CHAR_REF_BG' attached without detected unnamed/background human cues — "
                "omit '@CHAR_REF_BG' on pure zero-human prop scenes"
            )

        # 3B. Pure White Skin Invariant on static scenes
        for label, matched in find_forbidden_skin_tones(v_prompt):
            errors.append(
                f"Scene {s_num}: forbidden skin-tone wording '{matched}' ({label}) in visual_prompt — "
                "ep06+ mandates pure white skin for ALL human characters"
            )

        has_human = bool(
            has_mc
            or cast_handles_upper
            or has_bg_prompt
            or (explicit_bg is True)
            or unnamed_hits
        )
        if has_human and not EP06_PURE_WHITE_SKIN_RE.search(v_prompt):
            errors.append(
                f"Scene {s_num}: ep06+ human scene visual_prompt is missing the pure-white-skin invariant "
                "(include 'pure white round head and pure white skin')"
            )


def validate_facts_bank(errors: list, facts_path: Path = None) -> None:
    """Validate config/facts_bank.json schema when present (ep06+ only: required keys, unique ids, >=20 entries)."""
    if facts_path is None:
        candidates = [FACTS_BANK_PATH, Path.cwd() / "config" / "facts_bank.json"]
        facts_path = next((p for p in candidates if p.exists()), None)
    if facts_path is None or not facts_path.exists():
        return
    try:
        data = json.loads(facts_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"config/facts_bank.json: invalid JSON ({exc})")
        return

    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict) and isinstance(data.get("facts"), list):
        entries = data["facts"]
    else:
        errors.append("config/facts_bank.json: expected a JSON array or an object with a 'facts' list")
        return

    if len(entries) < FACTS_BANK_MIN_ENTRIES:
        errors.append(
            f"config/facts_bank.json: has {len(entries)} entries (required >= {FACTS_BANK_MIN_ENTRIES})"
        )

    seen_ids = set()
    for idx, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            errors.append(f"config/facts_bank.json: entry #{idx} is not a JSON object")
            continue
        missing_keys = [k for k in FACTS_BANK_REQUIRED_KEYS if k not in entry]
        if missing_keys:
            errors.append(
                f"config/facts_bank.json: entry #{idx} missing required key(s) {missing_keys}"
            )
            continue
        for key in FACTS_BANK_REQUIRED_KEYS:
            val = entry.get(key)
            if key == "used_in":
                if val is not None and (not isinstance(val, str) or not sanitize_text(val)):
                    errors.append(
                        f"config/facts_bank.json: entry #{idx} ('{entry.get('id')}') has invalid 'used_in' "
                        "(expected null or non-empty episode string)"
                    )
            else:
                if not isinstance(val, str) or not sanitize_text(val):
                    errors.append(
                        f"config/facts_bank.json: entry #{idx} ('{entry.get('id')}') has empty/non-string '{key}'"
                    )
        norm_id = sanitize_text(str(entry.get("id") or "")).lower()
        if norm_id:
            if norm_id in seen_ids:
                errors.append(f"config/facts_bank.json: duplicate fact id '{entry.get('id')}'")
            else:
                seen_ids.add(norm_id)


def validate_ep06_outro_cliches(rows: list, errors: list) -> None:
    """Flag banned wrap-up outro clichés in the final scenes of ep06+ episodes."""
    if not rows:
        return
    final_rows = rows[-EP06_OUTRO_WINDOW_SCENES:]
    for s_num, row, _has_mc, _v_type in final_rows:
        narr = row.get("narration_part", "")
        for label, pat in EP06_OUTRO_CLICHE_PATTERNS:
            if pat.search(narr):
                errors.append(
                    f"Scene {s_num}: forbidden ep06+ wrap-up outro cliché ('{label}') in final scene narration — "
                    "replace with a <=6s utility/binge bridge into the live End Screen"
                )


def validate_ep06_ftc_disclosure(ep_dir: Path, errors: list) -> None:
    """Require an explicit FTC disclosure line in ep06+ youtube_upload_pack.md when affiliate links/tags appear."""
    pack_path = ep_dir / "youtube_upload_pack.md"
    if not pack_path.exists():
        return
    try:
        content = pack_path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"youtube_upload_pack.md: could not read file ({exc})")
        return

    matched_triggers = []
    has_ftc_disclosure = False
    for line in content.splitlines():
        if EP06_CHECKLIST_LINE_RE.match(line):
            continue
        if EP06_FTC_DISCLOSURE_LINE_RE.search(line):
            has_ftc_disclosure = True
            continue
        for label, pat in EP06_AFFILIATE_TRIGGER_PATTERNS:
            if pat.search(line) and label not in matched_triggers:
                matched_triggers.append(label)

    if matched_triggers and not has_ftc_disclosure:
        errors.append(
            f"youtube_upload_pack.md: affiliate link/tag ({', '.join(matched_triggers)}) detected without a "
            "clear FTC disclosure line (ep06+; add an explicit affiliate/commission disclosure)"
        )


def validate_ep07_density_and_repetition(story_text: str, errors: list) -> None:
    """Enforce ep07+ Say-It-Once zero-repetition & high-density gates on 02_story_final.md."""
    if not story_text or not story_text.strip():
        return

    cleaned_lines = [sanitize_text(line) for line in story_text.splitlines()]
    cleaned_multiline = "\n".join(cleaned_lines)

    # 1. Non-trivial 4-gram phrase repetition check (>= 3 occurrences across 02_story_final.md)
    ngram_counts = Counter()
    for segment in EP07_SENTENCE_SPLIT_RE.split(cleaned_multiline):
        tokens = EP07_NGRAM_TOKEN_RE.findall(segment.lower())
        if len(tokens) < EP07_NGRAM_SIZE:
            continue
        for idx in range(len(tokens) - EP07_NGRAM_SIZE + 1):
            gram = tuple(tokens[idx:idx + EP07_NGRAM_SIZE])
            content_tokens = sum(1 for tok in gram if tok not in EP07_NGRAM_STOPWORDS)
            if content_tokens >= EP07_NGRAM_MIN_CONTENT_TOKENS:
                ngram_counts[gram] += 1

    repeated_ngrams = sorted(
        ((gram, count) for gram, count in ngram_counts.items() if count > EP07_NGRAM_MAX_OCCURRENCES),
        key=lambda item: (-item[1], item[0]),
    )
    for gram, count in repeated_ngrams[:10]:
        phrase = " ".join(gram)
        errors.append(
            f"02_story_final.md: ep07+ repetition violation — non-trivial 4-gram '{phrase}' "
            f"repeats {count} times (max {EP07_NGRAM_MAX_OCCURRENCES} allowed; enforce Say-It-Once pacing)"
        )
    if len(repeated_ngrams) > 10:
        errors.append(
            f"02_story_final.md: ep07+ repetition violation — {len(repeated_ngrams) - 10} additional "
            f"non-trivial 4-grams repeat >={EP07_NGRAM_MAX_OCCURRENCES + 1} times"
        )

    # 2. Dollar figure looping check across >= 4 separate quarters of 02_story_final.md
    words = sanitize_text(story_text).split()
    total_words = len(words)
    if total_words >= 4:
        dollar_quarters = defaultdict(set)
        dollar_display = {}
        for idx, word in enumerate(words):
            quarter = min(3, (idx * 4) // total_words)
            for match in EP07_DOLLAR_TOKEN_RE.findall(word):
                norm_dollar = match.replace(",", "")
                dollar_quarters[norm_dollar].add(quarter)
                dollar_display.setdefault(norm_dollar, match)
        for norm_dollar in sorted(dollar_quarters):
            quarters = sorted(dollar_quarters[norm_dollar])
            if len(quarters) > EP07_DOLLAR_MAX_QUARTERS:
                disp = dollar_display[norm_dollar]
                q_labels = ", ".join(f"Q{q + 1}" for q in quarters)
                errors.append(
                    f"02_story_final.md: ep07+ Say-It-Once violation — dollar figure '{disp}' "
                    f"repeats across all {len(quarters)} quarters ({q_labels}); "
                    "state opening math ONCE and introduce fresh scenarios/facts in later blocks"
                )


def _format_tts_currency_suggestion(amount: str, noun: str) -> str:
    raw = amount.lstrip("$")
    if raw in {"0", "0.00"}:
        return f"zero-dollar {noun}"
    return f"{raw}-dollar {noun}"


def validate_ep07_tts_currency(story_text: str, rows: list, errors: list) -> None:
    """Flag ep07+ TTS-hostile adjectival currency ('$18 mug', '$0 banner') and raw '$0.01' in narration."""
    seen_hits = set()

    def _scan(text: str, label: str, dedupe_against_seen: bool = False) -> None:
        cleaned = sanitize_text(text)
        if not cleaned:
            return
        if EP07_RAW_ONE_CENT_RE.search(cleaned):
            hit_key = ("one_cent", "$0.01")
            if not (dedupe_against_seen and hit_key in seen_hits):
                seen_hits.add(hit_key)
                errors.append(
                    f"{label}: ep07+ TTS currency violation — raw '$0.01' detected "
                    "(TTS reads 'zero dollars and one cents'; rewrite as 'one cent')"
                )
        for match in EP07_ADJECTIVAL_DOLLAR_RE.finditer(cleaned):
            amount = match.group(1)
            next_word = match.group(2)
            norm_word = next_word.strip("'-").lower()
            if not norm_word or norm_word in EP07_TTS_SAFE_POST_CURRENCY_WORDS:
                continue
            hit_key = ("adj", f"{amount.lower()} {norm_word}")
            if dedupe_against_seen and hit_key in seen_hits:
                continue
            seen_hits.add(hit_key)
            suggestion = _format_tts_currency_suggestion(amount, next_word)
            errors.append(
                f"{label}: ep07+ TTS currency violation — adjectival currency '{amount} {next_word}' "
                f"before noun (rewrite as TTS-safe phrasing like '{suggestion}')"
            )

    for s_num, row, _has_mc, _v_type in rows:
        _scan(row.get("narration_part", ""), f"Scene {s_num}", dedupe_against_seen=False)
    _scan(story_text, "02_story_final.md", dedupe_against_seen=bool(rows))


def validate_ep07_percentage_equations(story_text: str, ep_dir: Path, errors: list) -> None:
    """Verify explicit '$X +/- Y% = $Z' and '$X +/- Y%-W% = $Z' equations in 02_story_final.md and motion/*.html."""

    def _check_text(raw_text: str, source_label: str) -> None:
        cleaned = sanitize_text(html.unescape(raw_text))
        if not cleaned:
            return
        for m in EP07_PCT_EQUATION_RE.finditer(cleaned):
            base = float(m.group(1).replace(",", ""))
            op = m.group(2)
            if m.group(5) is not None:
                p_lo = p_hi = float(m.group(5))
            else:
                p1, p2 = float(m.group(3)), float(m.group(4))
                p_lo, p_hi = min(p1, p2), max(p1, p2)
            actual = float(m.group(6).replace(",", ""))
            if op == "+":
                exp_lo = base * (1.0 + p_lo / 100.0)
                exp_hi = base * (1.0 + p_hi / 100.0)
            else:
                exp_lo = base * (1.0 - p_hi / 100.0)
                exp_hi = base * (1.0 - p_lo / 100.0)
            min_ok = exp_lo * (1.0 - EP07_PCT_ARITHMETIC_TOL)
            max_ok = exp_hi * (1.0 + EP07_PCT_ARITHMETIC_TOL)
            if actual < min_ok or actual > max_ok:
                exp_desc = f"${exp_lo:.2f}" if p_lo == p_hi else f"${exp_lo:.2f}-${exp_hi:.2f}"
                errors.append(
                    f"{source_label}: ep07+ percentage arithmetic error — '{m.group(0)}' is invalid "
                    f"(expected {exp_desc} within ±2% tolerance, got ${actual:g})"
                )

    _check_text(story_text, "02_story_final.md")

    motion_dir = ep_dir / "motion"
    if motion_dir.exists():
        for html_path in sorted(motion_dir.glob("*.html")):
            try:
                raw_html = html_path.read_text(encoding="utf-8")
            except OSError:
                continue
            visible = EP07_STYLE_OR_SCRIPT_RE.sub(" ", raw_html)
            visible = EP07_HTML_TAG_RE.sub(" ", visible)
            _check_text(visible, f"Motion HTML ({html_path.name})")


def _svg_safe_float(raw, default=None):
    if raw is None:
        return default
    cleaned = str(raw).strip().lower()
    if cleaned.endswith("px"):
        cleaned = cleaned[:-2].strip()
    try:
        return float(cleaned)
    except ValueError:
        return default


def _svg_local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _eval_js_final_value(expr: str, js_max_vars: dict):
    """Safely evaluate simple final-frame (p=1.0) numeric SVG animation expressions without eval()."""
    cleaned = expr.strip()
    cleaned = re.sub(r"\.toFixed\([^)]*\)", "", cleaned).strip()
    while cleaned.startswith("(") and cleaned.endswith(")"):
        inner = cleaned[1:-1].strip()
        if inner.count("(") == inner.count(")"):
            cleaned = inner
        else:
            break

    lerp_m = re.match(r"lerp\(\s*([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)\s*,", cleaned)
    if lerp_m:
        return float(lerp_m.group(2))

    if cleaned in js_max_vars:
        return js_max_vars[cleaned]

    mult_m = re.match(r"^([+-]?\d+(?:\.\d+)?)\s*\*\s*[A-Za-z_]\w*$", cleaned)
    if mult_m:
        return float(mult_m.group(1))

    # Linear sum/difference of numeric literals and known JS max-height variables (e.g. "210 - h2 - 24")
    tokens = re.findall(r"[+-]?|\d+(?:\.\d+)?|[A-Za-z_]\w*", cleaned)
    tokens = [t for t in tokens if t]
    if not tokens:
        return None
    total = 0.0
    sign = 1.0
    parsed_any = False
    for tok in tokens:
        if tok == "+":
            sign = 1.0
            continue
        if tok == "-":
            sign = -1.0
            continue
        if tok in js_max_vars:
            total += sign * js_max_vars[tok]
            sign = 1.0
            parsed_any = True
        else:
            try:
                total += sign * float(tok)
                sign = 1.0
                parsed_any = True
            except ValueError:
                return None
    return total if parsed_any else None


def _parse_svg_js_final_attrs(html_text: str) -> tuple:
    """Extract final-frame (p=1.0) JS-animated 'height' and 'y' values keyed by SVG element id."""
    script_text = "\n".join(EP07_SCRIPT_BLOCK_RE.findall(html_text))
    if not script_text:
        return {}, {}
    var_to_id = {m.group(1): m.group(2) for m in EP07_JS_GET_ELEM_RE.finditer(script_text)}
    js_max_vars = {m.group(1): float(m.group(2)) for m in EP07_JS_MAX_MULT_RE.finditer(script_text)}
    anim_height = {}
    anim_y = {}
    for m in EP07_JS_SET_ATTR_RE.finditer(script_text):
        var_name, attr_name, expr = m.group(1), m.group(2), m.group(3)
        elem_id = var_to_id.get(var_name, var_name)
        val = _eval_js_final_value(expr, js_max_vars)
        if val is None:
            continue
        if attr_name == "height":
            anim_height[elem_id] = val
        elif attr_name == "y":
            anim_y[elem_id] = val
    return anim_height, anim_y


def validate_ep07_motion_bar_charts(ep_dir: Path, errors: list) -> None:
    """Validate ep07+ motion/*.html SVG <rect> bar charts for labels, >=16px header clearance, and bar order."""
    motion_dir = ep_dir / "motion"
    if not motion_dir.exists():
        return

    for html_path in sorted(motion_dir.glob("*.html")):
        try:
            html_text = html_path.read_text(encoding="utf-8")
        except OSError:
            continue
        svg_match = EP07_SVG_BLOCK_RE.search(html_text)
        if not svg_match:
            continue
        try:
            svg_root = ET.fromstring(svg_match.group(0))
        except ET.ParseError:
            continue

        anim_height, anim_y = _parse_svg_js_final_attrs(html_text)

        containers = [svg_root] + [el for el in svg_root.iter() if _svg_local_tag(el.tag) == "g"]
        for container in containers:
            direct_rects = [ch for ch in list(container) if _svg_local_tag(ch.tag) == "rect"]
            if len(direct_rects) < 2:
                continue

            parsed_rects = []
            for r in direct_rects:
                rid = (r.attrib.get("id") or "").strip()
                x = _svg_safe_float(r.attrib.get("x"))
                y = _svg_safe_float(r.attrib.get("y"))
                w = _svg_safe_float(r.attrib.get("width"))
                h = _svg_safe_float(r.attrib.get("height"))
                if x is None or y is None or w is None or h is None:
                    continue
                fill = (r.attrib.get("fill") or "").strip().lower()
                if fill.startswith("url(") or w >= 600 or h >= 500:
                    continue
                baseline = y + h
                final_h = anim_height.get(rid, h) if rid else h
                final_top_y = anim_y.get(rid, baseline - final_h) if rid else (baseline - final_h)
                parsed_rects.append({
                    "id": rid,
                    "label_id": rid or f"x={x:g}",
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "baseline": baseline,
                    "final_h": final_h,
                    "final_top_y": final_top_y,
                })

            id_bars = [r for r in parsed_rects if r["id"] and EP07_BAR_ID_RE.match(r["id"])]
            if len(id_bars) >= 2:
                bars = sorted(id_bars, key=lambda b: b["x"])
            else:
                # Geometric fallback: >=2 vertical bars sharing a common bottom baseline
                candidate_bars = [r for r in parsed_rects if 10.0 <= r["w"] <= 400.0]
                by_base = defaultdict(list)
                for r in candidate_bars:
                    by_base[round(r["baseline"] / 2.0) * 2.0].append(r)
                bars = []
                for group_rects in by_base.values():
                    distinct_x = {round(r["x"], 1) for r in group_rects}
                    if len(distinct_x) >= 2 and any(r["final_h"] >= 30.0 for r in group_rects):
                        bars = sorted(group_rects, key=lambda b: b["x"])
                        break

            if len(bars) < 2:
                continue

            direct_texts = []
            for ch in list(container):
                if _svg_local_tag(ch.tag) != "text":
                    continue
                txt = sanitize_text("".join(ch.itertext()))
                if not txt:
                    continue
                tid = (ch.attrib.get("id") or "").strip()
                tx = _svg_safe_float(ch.attrib.get("x"), 0.0)
                ty = anim_y.get(tid, _svg_safe_float(ch.attrib.get("y"), 0.0)) if tid else _svg_safe_float(ch.attrib.get("y"), 0.0)
                fs = _svg_safe_float(ch.attrib.get("font-size"), 36.0)
                direct_texts.append({
                    "id": tid,
                    "txt": txt,
                    "tx": tx,
                    "ty": ty,
                    "fs": fs,
                    "is_animated": bool(tid and tid in anim_y),
                })

            if not direct_texts:
                errors.append(
                    f"Motion SVG ({html_path.name}): ep07+ bar chart has {len(bars)} <rect> bars "
                    "but zero <text> labels"
                )
                continue

            min_bar_x = min(b["x"] for b in bars)
            max_bar_right = max(b["x"] + b["w"] for b in bars)
            mid_x = (min_bar_x + max_bar_right) / 2.0
            min_baseline = min(b["baseline"] for b in bars)

            headers = []
            bar_aligned = {idx: [] for idx in range(len(bars))}
            for t in direct_texts:
                tid_low = t["id"].lower()
                is_explicit_val = bool(
                    t["is_animated"]
                    or re.match(r"^(?:t|v|val|lbl|label)[_-]?\d+$", tid_low)
                )
                is_explicit_hdr = bool(re.match(r"^(?:title|header|heading)", tid_low))
                matched_bars = [
                    idx for idx, b in enumerate(bars)
                    if (b["x"] - 40.0) <= t["tx"] <= (b["x"] + b["w"] + 40.0)
                ]
                if is_explicit_hdr:
                    headers.append(t)
                elif not matched_bars and t["ty"] < min_baseline - 20.0:
                    headers.append(t)
                elif matched_bars:
                    best_idx = min(
                        matched_bars,
                        key=lambda idx: abs(t["tx"] - (bars[idx]["x"] + bars[idx]["w"] / 2.0)),
                    )
                    bar_aligned[best_idx].append((t, is_explicit_val))

            # If a 3+ bar chart centers its header over the middle bar, promote the topmost non-animated text
            if not headers:
                centered_candidates = []
                for idx, items in bar_aligned.items():
                    above_items = [(t, is_val) for t, is_val in items if t["ty"] < min_baseline]
                    if len(above_items) >= 2:
                        non_val = [t for t, is_val in above_items if not is_val and abs(t["tx"] - mid_x) <= 90.0]
                        if non_val:
                            top_hdr = min(non_val, key=lambda t: t["ty"])
                            centered_candidates.append((idx, top_hdr))
                for idx, top_hdr in centered_candidates:
                    headers.append(top_hdr)
                    bar_aligned[idx] = [(t, is_val) for t, is_val in bar_aligned[idx] if t is not top_hdr]

            missing_label_bars = [
                bars[idx]["label_id"] for idx in range(len(bars)) if not bar_aligned[idx]
            ]
            if missing_label_bars:
                errors.append(
                    f"Motion SVG ({html_path.name}): ep07+ bar chart is missing <text> labels "
                    f"for bar(s) {missing_label_bars}"
                )

            header_y = max(h["ty"] for h in headers) if headers else None
            for idx, b in enumerate(bars):
                if header_y is not None and b["final_h"] > 0 and b["final_top_y"] < header_y + EP07_BAR_MIN_GAP_PX:
                    errors.append(
                        f"Motion SVG ({html_path.name}): ep07+ bar chart bar '{b['label_id']}' top "
                        f"(y={b['final_top_y']:.1f}) overlaps or leaves <16px gap below header (y={header_y:.1f})"
                    )
                for lbl, _is_val in bar_aligned[idx]:
                    if lbl["ty"] <= b["baseline"]:
                        lbl_top = lbl["ty"] - 0.75 * lbl["fs"]
                        if header_y is not None:
                            if lbl["ty"] <= header_y:
                                errors.append(
                                    f"Motion SVG ({html_path.name}): ep07+ bar chart inverted y-coordinate — "
                                    f"value label '{lbl['txt']}' (y={lbl['ty']:.1f}) sits above/on header (y={header_y:.1f})"
                                )
                            elif lbl_top < header_y + EP07_BAR_MIN_GAP_PX:
                                errors.append(
                                    f"Motion SVG ({html_path.name}): ep07+ bar chart vertical overlap — "
                                    f"value label '{lbl['txt']}' (top y={lbl_top:.1f}, baseline y={lbl['ty']:.1f}) "
                                    f"leaves <16px gap below header (y={header_y:.1f})"
                                )
                        if b["final_h"] > 0 and (b["final_top_y"] - EP07_BAR_MIN_GAP_PX) < lbl["ty"] <= (b["final_top_y"] + 12.0):
                            errors.append(
                                f"Motion SVG ({html_path.name}): ep07+ bar chart label collision — "
                                f"value label '{lbl['txt']}' (y={lbl['ty']:.1f}) leaves <16px gap above "
                                f"bar '{b['label_id']}' top (y={b['final_top_y']:.1f})"
                            )

            for h in headers:
                header_pcts = [float(p) for p in EP07_PCT_TOKEN_RE.findall(h["txt"])]
                if len(header_pcts) != len(bars):
                    continue
                bar_pcts = []
                for idx in range(len(bars)):
                    found_pct = None
                    for lbl, _is_val in bar_aligned[idx]:
                        pm = EP07_PCT_TOKEN_RE.search(lbl["txt"])
                        if pm:
                            found_pct = float(pm.group(1))
                            break
                    if found_pct is not None:
                        bar_pcts.append(found_pct)
                if len(bar_pcts) == len(bars) and sorted(header_pcts) == sorted(bar_pcts) and header_pcts != bar_pcts:
                    errors.append(
                        f"Motion SVG ({html_path.name}): ep07+ bar chart left-to-right order mismatch — "
                        f"header lists {header_pcts}% but bars left-to-right display {bar_pcts}%"
                    )


def validate_ep07_no_assumed_viewer_dollars(
    ep_dir: Path,
    story_text: str,
    rows: list,
    errors: list,
) -> None:
    """Ban ep07+ assumed/random personal viewer dollar losses in titles, hooks, and viewer-directed narration."""

    def _check_title_or_hook(text: str, label: str) -> None:
        cleaned = sanitize_text(text)
        if not cleaned:
            return
        m = EP07_ASSUMED_VIEWER_DOLLAR_RE.search(cleaned) or EP07_RECURRING_LOSS_DOLLAR_RE.search(cleaned)
        if m:
            errors.append(
                f"{label}: ep07+ assumed viewer dollar violation — '{m.group(0)}' "
                "(do not guess how much money the viewer personally loses/spends; "
                "state generally that you pay more and reserve dollar figures for concrete menu/study examples)"
            )

    # 1. Check 00_packaging_lock.json titles
    lock_path = ep_dir / "00_packaging_lock.json"
    if lock_path.exists():
        try:
            lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            lock_data = {}
        if isinstance(lock_data, dict):
            locked_title = str(lock_data.get("locked_title") or "")
            if locked_title:
                _check_title_or_hook(locked_title, "00_packaging_lock.json (locked_title)")
            for idx, vp in enumerate(lock_data.get("variant_packages") or [], start=1):
                if isinstance(vp, dict) and vp.get("title"):
                    var_name = vp.get("variant") or str(idx)
                    _check_title_or_hook(
                        str(vp["title"]),
                        f"00_packaging_lock.json (Variant {var_name} title)",
                    )

    # 2. Check youtube_upload_pack.md titles
    for label, title, _thumb in parse_upload_pack_pairs(ep_dir / "youtube_upload_pack.md"):
        _check_title_or_hook(title, label)

    # 3. Check opening hook scenes (1..6) strictly, and all later scenes for viewer-targeted assumed losses
    seen_hits = set()
    for s_num, row, _has_mc, _v_type in rows:
        narr = sanitize_text(row.get("narration_part", ""))
        if not narr:
            continue
        if s_num <= EP07_OPENING_HOOK_SCENES:
            m = EP07_ASSUMED_VIEWER_DOLLAR_RE.search(narr) or EP07_RECURRING_LOSS_DOLLAR_RE.search(narr)
            if m:
                seen_hits.add(m.group(0).lower())
                errors.append(
                    f"Scene {s_num}: ep07+ assumed viewer dollar violation in opening hook — '{m.group(0)}' "
                    "(opening hook must not invent personal viewer dollar losses)"
                )
        else:
            m_direct = EP07_ASSUMED_VIEWER_DOLLAR_RE.search(narr)
            m_rec = EP07_RECURRING_LOSS_DOLLAR_RE.search(narr)
            if m_direct:
                seen_hits.add(m_direct.group(0).lower())
                errors.append(
                    f"Scene {s_num}: ep07+ assumed viewer dollar violation — '{m_direct.group(0)}' "
                    "(do not claim how much the viewer personally loses/spends)"
                )
            elif m_rec and not EP07_EXAMPLE_SUBJECT_RE.search(narr):
                seen_hits.add(m_rec.group(0).lower())
                errors.append(
                    f"Scene {s_num}: ep07+ assumed recurring dollar loss — '{m_rec.group(0)}' "
                    "(use specific dollar totals only inside named concrete examples or real studies)"
                )

    # 4. Also scan 02_story_final.md directly (catches fixtures with story-only edits)
    if story_text:
        sentences = [sanitize_text(s) for s in EP07_SENTENCE_SPLIT_RE.split(story_text) if sanitize_text(s)]
        for idx, sent in enumerate(sentences, start=1):
            m_direct = EP07_ASSUMED_VIEWER_DOLLAR_RE.search(sent)
            m_rec = EP07_RECURRING_LOSS_DOLLAR_RE.search(sent)
            if m_direct and m_direct.group(0).lower() not in seen_hits:
                seen_hits.add(m_direct.group(0).lower())
                errors.append(
                    f"02_story_final.md (Sentence {idx}): ep07+ assumed viewer dollar violation — '{m_direct.group(0)}'"
                )
            elif idx <= EP07_OPENING_HOOK_SCENES and m_rec and m_rec.group(0).lower() not in seen_hits:
                seen_hits.add(m_rec.group(0).lower())
                errors.append(
                    f"02_story_final.md (Sentence {idx}): ep07+ assumed viewer dollar violation in hook — '{m_rec.group(0)}'"
                )
            elif m_rec and not EP07_EXAMPLE_SUBJECT_RE.search(sent) and m_rec.group(0).lower() not in seen_hits:
                seen_hits.add(m_rec.group(0).lower())
                errors.append(
                    f"02_story_final.md (Sentence {idx}): ep07+ assumed recurring dollar loss — '{m_rec.group(0)}'"
                )


def validate_ep07_b1_plain_english(
    story_text: str,
    rows: list,
    errors: list,
    max_words_per_sentence: int = None,
    max_commas_per_sentence: int = None,
) -> None:
    """Enforce ep07+ Max CEFR B1 Plain-English Law (harmonized with config/locked_preferences.json RL-5)."""
    word_cap = max_words_per_sentence if isinstance(max_words_per_sentence, int) and max_words_per_sentence > 0 else EP07_B1_MAX_WORDS_PER_SENTENCE
    comma_cap = max_commas_per_sentence if isinstance(max_commas_per_sentence, int) and max_commas_per_sentence >= 0 else EP07_B1_MAX_COMMAS_PER_SENTENCE
    seen_jargon = set()

    def _scan_sentence(text: str, label: str, dedupe: bool = False) -> None:
        cleaned = sanitize_text(text)
        if not cleaned:
            return
        for term, pat in EP07_B1_BANNED_JARGON_PATTERNS:
            if pat.search(cleaned):
                key = ("jargon", term)
                if dedupe and key in seen_jargon:
                    continue
                seen_jargon.add(key)
                errors.append(
                    f"{label}: ep07+ CEFR B1 violation — banned C1/C2 jargon '{term}' "
                    "(replace with simple, everyday B1 English words)"
                )
        if ";" in cleaned:
            key = ("semi", cleaned.lower())
            if not (dedupe and key in seen_jargon):
                seen_jargon.add(key)
                errors.append(
                    f"{label}: ep07+ CEFR B1 sentence complexity violation — semicolon ';' detected "
                    "(split into two short, simple B1 sentences)"
                )
        words = cleaned.split()
        if len(words) > word_cap:
            key = ("len", cleaned.lower())
            if not (dedupe and key in seen_jargon):
                seen_jargon.add(key)
                errors.append(
                    f"{label}: ep07+ CEFR B1 sentence length violation — {len(words)} words "
                    f"(max {word_cap}; target 6-14 words per simple sentence)"
                )
        non_num_commas = EP07_NUMERIC_COMMA_RE.sub("", cleaned).count(",")
        if non_num_commas > comma_cap:
            key = ("comma", cleaned.lower())
            if not (dedupe and key in seen_jargon):
                seen_jargon.add(key)
                errors.append(
                    f"{label}: ep07+ CEFR B1 clause complexity violation — {non_num_commas} commas in one sentence "
                    "(break dense multi-clause sentence into short simple B1 sentences)"
                )

    for s_num, row, _has_mc, _v_type in rows:
        _scan_sentence(row.get("narration_part", ""), f"Scene {s_num}", dedupe=False)

    if story_text:
        for idx, sent in enumerate(
            [sanitize_text(s) for s in EP07_SENTENCE_SPLIT_RE.split(story_text) if sanitize_text(s)],
            start=1,
        ):
            _scan_sentence(sent, f"02_story_final.md (Sentence {idx})", dedupe=bool(rows))


def load_locked_preferences(warnings: list = None, path: Path = None) -> dict:
    """Load canonical 5-Red-Line locks from config/locked_preferences.json."""
    defaults = {
        "schema_version": "v1",
        "applies_from_episode": "ep08",
        "allow_screen_shake": False,
        "allow_transition_audio": False,
        "allow_stray_opening_text": False,
        "allow_arbitrary_dollar_figures": False,
        "target_english_level": "B1",
        "red_lines": {
            "RL-1_screen_shake": {
                "allow_screen_shake": False,
                "allow_ken_burns": False,
                "allow_pacing_guard": False,
                "allowed_camera_motions": ["static"],
            },
            "RL-2_transition_audio": {
                "allow_transition_audio": False,
                "allow_sfx": False,
                "allowed_sfx_tags": ["", "none", "off"],
            },
            "RL-3_stray_opening_text": {
                "allow_stray_opening_text": False,
                "opening_scene_window": 3,
            },
            "RL-4_arbitrary_dollar_figures": {
                "allow_arbitrary_dollar_figures": False,
            },
            "RL-5_english_level": {
                "target_english_level": "B1",
                "max_words_per_sentence": EP07_B1_MAX_WORDS_PER_SENTENCE,
                "max_commas_per_sentence": EP07_B1_MAX_COMMAS_PER_SENTENCE,
            },
        },
    }
    target = path if path is not None else LOCKED_PREFERENCES_PATH
    if not target.is_file():
        return defaults
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
        if warnings is not None:
            warnings.append(f"config/locked_preferences.json: expected JSON object, using defaults")
    except (OSError, json.JSONDecodeError) as exc:
        if warnings is not None:
            warnings.append(f"config/locked_preferences.json: could not parse ({exc}), using defaults")
    return defaults


def parse_locked_min_episode(prefs: dict) -> int:
    """Parse applies_from_episode (e.g. 'ep08') into numeric threshold (default 8)."""
    raw = str((prefs or {}).get("applies_from_episode") or "ep08").strip()
    m = EPISODE_NUM_RE.search(raw)
    return int(m.group(1)) if m else 8


def validate_ep08_locked_preferences(
    ep_dir: Path,
    bible: dict,
    rows: list,
    locked_prefs: dict,
    errors: list,
) -> None:
    """Enforce ep08+ RL-1 (0 screen shake), RL-2 (0 transition audio), and RL-3 (no stray opening text) from config/locked_preferences.json."""
    prefs = locked_prefs or {}
    red_lines = prefs.get("red_lines") if isinstance(prefs.get("red_lines"), dict) else {}
    rl1 = red_lines.get("RL-1_screen_shake") if isinstance(red_lines.get("RL-1_screen_shake"), dict) else {}
    rl2 = red_lines.get("RL-2_transition_audio") if isinstance(red_lines.get("RL-2_transition_audio"), dict) else {}
    rl3 = red_lines.get("RL-3_stray_opening_text") if isinstance(red_lines.get("RL-3_stray_opening_text"), dict) else {}

    allow_shake = bool(prefs.get("allow_screen_shake", rl1.get("allow_screen_shake", False)))
    allowed_cams = {
        str(c).strip().lower() for c in (rl1.get("allowed_camera_motions") or ["static"])
    }
    allow_trans_audio = bool(prefs.get("allow_transition_audio", rl2.get("allow_transition_audio", False)))
    allowed_sfx = {
        str(s).strip().lower() for s in (rl2.get("allowed_sfx_tags") or ["", "none", "off"])
    }
    allow_stray_text = bool(prefs.get("allow_stray_opening_text", rl3.get("allow_stray_opening_text", False)))
    raw_window = rl3.get("opening_scene_window", 3)
    opening_window = raw_window if isinstance(raw_window, int) and raw_window > 0 else 3

    # 1. Inspect 03_story_bible.json and optional render_config.json for forbidden overrides
    config_sources = []
    if isinstance(bible, dict):
        config_sources.append(("03_story_bible.json", bible))
        for sub_key in ("render_config", "preferences", "locked_preferences"):
            if isinstance(bible.get(sub_key), dict):
                config_sources.append((f"03_story_bible.json:{sub_key}", bible[sub_key]))
    render_cfg_path = ep_dir / "render_config.json"
    if render_cfg_path.is_file():
        try:
            rc_data = json.loads(render_cfg_path.read_text(encoding="utf-8"))
            if isinstance(rc_data, dict):
                config_sources.append(("render_config.json", rc_data))
                for sub_key in ("render_config", "preferences", "locked_preferences"):
                    if isinstance(rc_data.get(sub_key), dict):
                        config_sources.append((f"render_config.json:{sub_key}", rc_data[sub_key]))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"render_config.json: invalid JSON ({exc})")

    for src_label, cfg_obj in config_sources:
        if not allow_shake:
            for key in (
                "allow_screen_shake",
                "screen_shake",
                "enable_ken_burns",
                "ken_burns",
                "enable_pacing_guard",
                "pacing_guard",
            ):
                if cfg_obj.get(key) is True:
                    errors.append(
                        f"{src_label}: ep08+ RL-1 locked_preferences violation — '{key}=true' "
                        "is disallowed while allow_screen_shake=false in config/locked_preferences.json"
                    )
        if not allow_trans_audio:
            for key in (
                "allow_transition_audio",
                "transition_audio",
                "enable_sfx",
                "transition_sfx",
            ):
                if cfg_obj.get(key) is True:
                    errors.append(
                        f"{src_label}: ep08+ RL-2 locked_preferences violation — '{key}=true' "
                        "is disallowed while allow_transition_audio=false in config/locked_preferences.json"
                    )
            raw_ev = cfg_obj.get("sfx_events")
            if isinstance(raw_ev, (list, str)) and len(raw_ev) > 0:
                errors.append(
                    f"{src_label}: ep08+ RL-2 locked_preferences violation — non-empty 'sfx_events' "
                    "is disallowed while allow_transition_audio=false in config/locked_preferences.json"
                )
        if not allow_stray_text:
            for key in (
                "allow_stray_opening_text",
                "stray_opening_text",
                "opening_title_card",
                "opening_text_overlay",
            ):
                if cfg_obj.get(key) is True:
                    errors.append(
                        f"{src_label}: ep08+ RL-3 locked_preferences violation — '{key}=true' "
                        "is disallowed while allow_stray_opening_text=false in config/locked_preferences.json"
                    )

    # 2. Per-scene RL-1, RL-2, RL-3 checks across 04_scenes.csv
    for s_num, row, _has_mc, v_type in rows:
        cam = (row.get("camera_motion") or "static").strip().lower()
        sfx_tag = (row.get("sfx_tag") or "").strip().lower()
        v_prompt = row.get("visual_prompt", "")
        narr = row.get("narration_part", "")
        audio_cue = sanitize_text(str(row.get("audio_cue") or ""))

        if not allow_shake:
            if cam not in allowed_cams:
                errors.append(
                    f"Scene {s_num}: ep08+ RL-1 locked_preferences violation — camera_motion '{cam}' "
                    f"is disallowed while allow_screen_shake=false in config/locked_preferences.json "
                    f"(allowed: {sorted(allowed_cams)})"
                )
            vp_no_neg = EP08_SHAKE_NEGATION_RE.sub(" ", v_prompt)
            m_shake = EP08_SHAKE_CUE_RE.search(vp_no_neg)
            if m_shake:
                errors.append(
                    f"Scene {s_num}: ep08+ RL-1 locked_preferences violation — shake/wobble cue "
                    f"'{m_shake.group(0)}' in visual_prompt (0 screen shake locked in config/locked_preferences.json)"
                )

        if not allow_trans_audio:
            if sfx_tag not in allowed_sfx:
                errors.append(
                    f"Scene {s_num}: ep08+ RL-2 locked_preferences violation — sfx_tag '{sfx_tag}' "
                    f"is disallowed while allow_transition_audio=false in config/locked_preferences.json "
                    f"(allowed: {sorted(allowed_sfx)})"
                )
            if audio_cue:
                cue_no_neg = EP08_SFX_NEGATION_RE.sub(" ", audio_cue)
                m_sfx = EP08_TRANSITION_AUDIO_CUE_RE.search(cue_no_neg)
                if m_sfx:
                    errors.append(
                        f"Scene {s_num}: ep08+ RL-2 locked_preferences violation — transition audio cue "
                        f"'{m_sfx.group(0)}' in audio_cue (0 transition audio locked in config/locked_preferences.json)"
                    )

        if not allow_stray_text and s_num <= opening_window:
            if v_type in STATIC_VISUAL_TYPES:
                vp_txt_clean = EP08_TEXT_NEGATION_RE.sub(" ", v_prompt)
                m_txt = EP08_STRAY_OPENING_TEXT_RE.search(vp_txt_clean)
                if m_txt:
                    errors.append(
                        f"Scene {s_num}: ep08+ RL-3 locked_preferences violation — stray opening text cue "
                        f"'{m_txt.group(0)}' in opening static visual_prompt "
                        "(allow_stray_opening_text=false in config/locked_preferences.json)"
                    )
            if s_num == 1:
                m_pref = EP08_STRAY_NARR_PREFIX_RE.search(narr)
                if m_pref:
                    errors.append(
                        f"Scene 1: ep08+ RL-3 locked_preferences violation — stray opening title prefix "
                        f"'{m_pref.group(0).strip()}' in narration_part"
                    )

    # 3. Inspect motion/*.html for screen-shake / wobble keyframes or helpers (RL-1)
    if not allow_shake:
        motion_dir = ep_dir / "motion"
        if motion_dir.exists():
            for html_path in sorted(motion_dir.glob("*.html")):
                try:
                    html_text = html_path.read_text(encoding="utf-8")
                except OSError:
                    continue
                m_mshake = EP08_MOTION_SHAKE_RE.search(html_text)
                if m_mshake:
                    errors.append(
                        f"Motion HTML ({html_path.name}): ep08+ RL-1 locked_preferences violation — "
                        f"shake/wobble animation token '{m_mshake.group(0)}' detected "
                        "(0 screen shake locked in config/locked_preferences.json)"
                    )


def _compile_flat_transition_patterns(phrases: list) -> list:
    patterns = []
    for raw in phrases:
        phrase = sanitize_text(str(raw or "")).lower()
        if not phrase:
            continue
        escaped = re.escape(phrase)
        escaped = escaped.replace(r"\ ", r"\s+")
        escaped = escaped.replace(r",\s+", r",?\s+")
        escaped = escaped.replace(r"'s", r"(?:'s|\s+us)")
        patterns.append((phrase, re.compile(rf"\b{escaped}\b", re.IGNORECASE)))
    return patterns


def _is_person_name_candidate(name_str: str) -> bool:
    tokens = [tok.strip(".,;:'\"()").lower() for tok in name_str.split() if tok.strip(".,;:'\"()")]
    if not tokens:
        return False
    return all(tok not in EP08_NON_PERSON_CITATION_WORDS for tok in tokens)


def _find_multi_name_researcher_citations(text: str, cast_names_lower: set) -> list:
    hits = []
    seen = set()

    for m in EP08_THREE_PLUS_NAMES_RE.finditer(text):
        names = [m.group(1), m.group(2), m.group(3)]
        if not all(_is_person_name_candidate(n) for n in names):
            continue
        norm_names = {n.strip().lower() for n in names}
        if norm_names.issubset(cast_names_lower):
            continue
        matched = m.group(0)
        key = matched.lower()
        if key not in seen:
            seen.add(key)
            hits.append(matched)

    if EP08_CITATION_CONTEXT_RE.search(text):
        for m in EP08_TWO_FULL_NAMES_RE.finditer(text):
            n1, n2 = m.group(1), m.group(2)
            if not (_is_person_name_candidate(n1) and _is_person_name_candidate(n2)):
                continue
            if n1.strip().lower() in cast_names_lower or n2.strip().lower() in cast_names_lower:
                continue
            matched = m.group(0)
            key = matched.lower()
            if key not in seen and not any(key in existing for existing in seen):
                seen.add(key)
                hits.append(matched)

    return hits


def validate_ep08_narration_quality_gates(
    rows: list,
    locked_prefs: dict,
    global_cast: dict,
    errors: list,
    warnings: list,
) -> None:
    """Enforce ep08+ Quality Gates QG-1 (spoken narration), QG-2 (dollar cap), QG-3 (researcher citations), and QG-7 (flat transitions)."""
    qg_map = locked_prefs.get("quality_gates") if isinstance(locked_prefs.get("quality_gates"), dict) else {}
    qg1 = qg_map.get("QG-1_spoken_vs_visual_split") if isinstance(qg_map.get("QG-1_spoken_vs_visual_split"), dict) else {}
    qg2 = qg_map.get("QG-2_currency_repetition_cap") if isinstance(qg_map.get("QG-2_currency_repetition_cap"), dict) else {}
    qg7 = qg_map.get("QG-7_chapter_rehook_rule") if isinstance(qg_map.get("QG-7_chapter_rehook_rule"), dict) else {}

    allow_spoken_digits = bool(qg1.get("spoken_layer_digits_allowed", False))
    max_dollars_per_scene = qg2.get("max_per_scene", 1)
    if not isinstance(max_dollars_per_scene, int) or max_dollars_per_scene < 0:
        max_dollars_per_scene = 1
    max_dollars_window = qg2.get("max_per_rolling_window", 2)
    if not isinstance(max_dollars_window, int) or max_dollars_window < 1:
        max_dollars_window = 2
    rolling_window = qg2.get("rolling_window_scenes", 4)
    if not isinstance(rolling_window, int) or rolling_window < 2:
        rolling_window = 4

    banned_phrases = qg7.get("banned_flat_transitions")
    if not isinstance(banned_phrases, list) or not banned_phrases:
        banned_phrases = list(EP08_DEFAULT_BANNED_FLAT_TRANSITIONS)
    flat_transition_patterns = _compile_flat_transition_patterns(banned_phrases)

    cast_names_lower = set()
    for _handle, names in EP06_FALLBACK_ACTIVE_CAST.items():
        cast_names_lower.update(names)
    if isinstance(global_cast, dict):
        for entry in global_cast.values():
            if not isinstance(entry, dict):
                continue
            cname = sanitize_text(str(entry.get("name") or "")).lower()
            if cname:
                cast_names_lower.add(cname)
            for alias in entry.get("aliases") or []:
                aname = sanitize_text(str(alias or "")).lower()
                if aname:
                    cast_names_lower.add(aname)

    scene_dollar_counts = []

    for s_num, row, _has_mc, _v_type in rows:
        narr = sanitize_text(row.get("narration_part", ""))
        if not narr:
            scene_dollar_counts.append((s_num, 0))
            continue

        # QG-1: Strict Two-Layer Split — spoken narration must have zero raw digits, $, %, or multipliers
        if not allow_spoken_digits:
            scrubbed = narr
            for m in EP08_SPOKEN_MULTIPLIER_RE.finditer(narr):
                errors.append(
                    f"Scene {s_num}: ep08+ QG-1 spoken-narration violation — shorthand multiplier "
                    f"'{m.group(0)}' in narration_part (write natural spoken English for Kokoro-82M TTS, "
                    "e.g. 'three and a half times'; keep numeric shorthand in motion/*.html only)"
                )
            scrubbed = EP08_SPOKEN_MULTIPLIER_RE.sub(" ", scrubbed)

            for m in EP08_SPOKEN_CURRENCY_SYM_RE.finditer(scrubbed):
                errors.append(
                    f"Scene {s_num}: ep08+ QG-1 spoken-narration violation — currency symbol "
                    f"'{m.group(0)}' in narration_part (write spoken English words like "
                    "'one hundred forty-four dollars'; keep '$' on the visual layer only)"
                )
            scrubbed = EP08_SPOKEN_CURRENCY_SYM_RE.sub(" ", scrubbed)

            for m in EP08_SPOKEN_PERCENT_RE.finditer(scrubbed):
                errors.append(
                    f"Scene {s_num}: ep08+ QG-1 spoken-narration violation — percent symbol "
                    f"'{m.group(0)}' in narration_part (write spoken English words like "
                    "'fifty percent'; keep '%' on the visual layer only)"
                )
            scrubbed = EP08_SPOKEN_PERCENT_RE.sub(" ", scrubbed)

            for m in EP08_SPOKEN_RAW_DIGIT_RE.finditer(scrubbed):
                errors.append(
                    f"Scene {s_num}: ep08+ QG-1 spoken-narration violation — raw digit token "
                    f"'{m.group(0)}' in narration_part (write numbers and decades as spoken English words "
                    "for Kokoro-82M TTS, e.g. 'back in the eighties'; keep digits on the visual layer only)"
                )

        # QG-2: Currency word repetition cap (per-scene and rolling 4-scene window)
        dollar_hits = EP08_DOLLAR_WORD_RE.findall(narr)
        d_count = len(dollar_hits)
        scene_dollar_counts.append((s_num, d_count))
        if d_count > max_dollars_per_scene:
            errors.append(
                f"Scene {s_num}: ep08+ QG-2 currency repetition violation — 'dollar'/'dollars' appears "
                f"{d_count} times in one scene (max {max_dollars_per_scene}; pair amounts like "
                "'one hundred forty-four and seventy-four dollars' or drop the repeated word)"
            )

        # QG-3: Researcher & citation compression (ban 2+ / 3+ named researcher lists)
        for cite_hit in _find_multi_name_researcher_citations(narr, cast_names_lower):
            errors.append(
                f"Scene {s_num}: ep08+ QG-3 researcher citation violation — multi-name citation list "
                f"'{cite_hit}' in narration_part (use at most 1 lead name plus 'and his/her colleagues' "
                "or an unnamed collective like 'researchers')"
            )

        # QG-7: Ban flat topic-transition openers
        for phrase, pat in flat_transition_patterns:
            m_flat = pat.search(narr)
            if m_flat:
                errors.append(
                    f"Scene {s_num}: ep08+ QG-7 flat transition violation — banned filler opener "
                    f"'{m_flat.group(0)}' in narration_part (open every chapter or topic pivot with a "
                    "1-2 short B1 sentence Mini-Hook)"
                )

    # QG-2 rolling 4-scene window check
    if len(scene_dollar_counts) >= 2:
        last_flagged_end = -1
        for idx in range(len(scene_dollar_counts)):
            win = scene_dollar_counts[idx : idx + rolling_window]
            total_d = sum(c for _, c in win)
            if total_d > max_dollars_window:
                start_s = win[0][0]
                end_s = win[-1][0]
                if end_s > last_flagged_end:
                    last_flagged_end = end_s
                    errors.append(
                        f"Scenes {start_s}-{end_s}: ep08+ QG-2 currency repetition violation — "
                        f"'dollar'/'dollars' appears {total_d} times across a {len(win)}-scene window "
                        f"(max {max_dollars_window} per {rolling_window}-scene window; omit repeated "
                        "currency words or vary with 'bucks', 'that amount', 'the difference', or 'half as much')"
                    )


def validate_ep08_opening_cliches(story_text: str, errors: list) -> None:
    """Flag ep08+ dismissive 'Forget ...' / spreadsheet opening clichés in the first 6 sentences."""
    if not story_text or not story_text.strip():
        return
    cleaned_lines = [sanitize_text(line) for line in story_text.splitlines()]
    cleaned_multiline = "\n".join(cleaned_lines)
    sentences = []
    for raw_seg in EP08_SENTENCE_SPLIT_RE.split(cleaned_multiline):
        seg = raw_seg.strip().lstrip("\"'“‘(").strip()
        if seg:
            sentences.append(seg)
        if len(sentences) >= EP08_OPENING_SENTENCE_LIMIT:
            break
    for idx, sent in enumerate(sentences, start=1):
        starts_forget = bool(EP08_OPENING_FORGET_START_RE.match(sent))
        has_spreadsheet_cliche = bool(EP08_OPENING_SPREADSHEET_CLICHE_RE.search(sent))
        if starts_forget or has_spreadsheet_cliche:
            snippet = sent if len(sent) <= 80 else sent[:77].rstrip() + "..."
            errors.append(
                f"02_story_final.md (Sentence {idx}): ep08+ opening cliché violation — "
                f"dismissive 'Forget ...' / spreadsheet opener banned in first {EP08_OPENING_SENTENCE_LIMIT} sentences: "
                f"'{snippet}'"
            )


V3_TYPE_D_TOKENS = frozenset({
    "type_d",
    "type_d_comparison_card",
    "d",
    "comparison_card",
    "split_compare",
    "two_column_compare",
})


def load_motion_specs(warnings: list = None, path: Path = None) -> dict:
    """Load v3 motion, pacing, and Act-3 retention specs from config/motion_specs.json if present."""
    cfg_path = path or MOTION_SPECS_PATH
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
        if warnings is not None:
            warnings.append("config/motion_specs.json: expected JSON object, using defaults")
    except (OSError, json.JSONDecodeError) as exc:
        if warnings is not None:
            warnings.append(f"config/motion_specs.json: could not parse ({exc}), using defaults")
    return {}


def load_audio_specs(warnings: list = None, path: Path = None) -> dict:
    """Load v3 TTS prosody and FFmpeg mastering specs from config/audio_specs.json if present."""
    cfg_path = path or AUDIO_SPECS_PATH
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
        if warnings is not None:
            warnings.append("config/audio_specs.json: expected JSON object, using defaults")
    except (OSError, json.JSONDecodeError) as exc:
        if warnings is not None:
            warnings.append(f"config/audio_specs.json: could not parse ({exc}), using defaults")
    return {}


def _parse_schema_version_int(raw_val) -> int:
    """Parse schema_version value ('v3', '3', 3) into an int (0 if absent/unparseable)."""
    if isinstance(raw_val, bool) or raw_val is None:
        return 0
    if isinstance(raw_val, int):
        return raw_val
    text = str(raw_val).strip().lower()
    if text.startswith("v"):
        text = text[1:]
    return int(text) if text.isdigit() else 0


def episode_declares_v3(bible: dict, rows: list, norm_v2_by_scene: dict, min_ver: int = 3) -> bool:
    """Return True strictly when episode metadata or any scene row declares schema_version >= min_ver."""
    if isinstance(bible, dict) and _parse_schema_version_int(bible.get("schema_version")) >= min_ver:
        return True
    for s_num, row, _has_mc, _v_type in rows:
        if _parse_schema_version_int(row.get("schema_version")) >= min_ver:
            return True
        norm = norm_v2_by_scene.get(s_num)
        if isinstance(norm, dict) and _parse_schema_version_int(norm.get("schema_version")) >= min_ver:
            return True
    return False


def _is_v3_type_d_scene(row: dict, v_type: str) -> bool:
    """Detect whether a motion scene is a Type D comparison card."""
    if v_type != "motion":
        return False
    for col in ("motion_tier", "motion_type", "motion_archetype"):
        val = str(row.get(col) or "").strip().lower()
        if val in V3_TYPE_D_TOKENS:
            return True
    return False


def validate_v3_specs(
    bible: dict,
    rows: list,
    motion_specs: dict,
    audio_specs: dict,
    errors: list,
):
    """
    Enforce v3 Motion/Retention/Audio hard gates ONLY for episodes declaring schema_version >= 3:
      1. Zero consecutive motion scenes and min_static_gap_sec >= 12.
      2. Type D comparison card count <= 3 and min gap >= 150s.
      3. Zero banned verbal closing cues in the final 15% of scenes.
      4. Optional speed ([0.92, 1.04]) and exaggeration ([0.40, 0.75]) bounds if columns exist.
    """
    motion_budget = motion_specs.get("motion_budget") if isinstance(motion_specs.get("motion_budget"), dict) else {}
    min_static_gap_sec = float(motion_budget.get("min_static_gap_sec", 12))
    tiers = motion_budget.get("tiers") if isinstance(motion_budget.get("tiers"), dict) else {}
    type_d_cfg = tiers.get("type_d_comparison_card") if isinstance(tiers.get("type_d_comparison_card"), dict) else {}
    max_type_d = int(type_d_cfg.get("max_per_episode", 3))
    type_d_min_gap_sec = float(type_d_cfg.get("min_gap_sec", 150))

    act3_cfg = motion_specs.get("narrative_act3") if isinstance(motion_specs.get("narrative_act3"), dict) else {}
    closing_cues = act3_cfg.get("forbid_verbal_closing_cues") or [
        "in conclusion",
        "to summarize",
        "to recap",
        "finally",
        "that's it for this video",
        "in the end",
    ]

    tts_cfg = audio_specs.get("tts_engines") if isinstance(audio_specs.get("tts_engines"), dict) else {}
    draft_cfg = tts_cfg.get("draft_fast") if isinstance(tts_cfg.get("draft_fast"), dict) else {}
    final_cfg = tts_cfg.get("final_expressive") if isinstance(tts_cfg.get("final_expressive"), dict) else {}
    speed_bounds = draft_cfg.get("speed_bounds") or [0.92, 1.04]
    exag_bounds = final_cfg.get("exaggeration_bounds") or [0.40, 0.75]
    speed_min, speed_max = float(speed_bounds[0]), float(speed_bounds[1])
    exag_min, exag_max = float(exag_bounds[0]), float(exag_bounds[1])

    elapsed_sec = 0.0
    prev_was_motion = False
    prev_motion_scene = None
    static_gap_since_motion = 0.0
    type_d_events = []

    for s_num, row, _has_mc, v_type in rows:
        narr = sanitize_text(row.get("narration_part", ""))
        pause_ms = str(row.get("pause_ms") or "0").strip()
        tts_rate = str(row.get("tts_rate") or "+6%").strip()
        dur_sec = estimate_scene_duration_sec(row, narr, pause_ms, tts_rate)

        if v_type == "motion":
            if prev_was_motion:
                errors.append(
                    f"Scene {s_num}: v3 motion violation — consecutive motion scene after Scene {prev_motion_scene} "
                    "(consecutive_motion must be 0)"
                )
            elif prev_motion_scene is not None and static_gap_since_motion < min_static_gap_sec:
                errors.append(
                    f"Scene {s_num}: v3 motion violation — static gap {static_gap_since_motion:.1f}s "
                    f"since Scene {prev_motion_scene} is below min_static_gap_sec ({min_static_gap_sec:.0f}s)"
                )
            if _is_v3_type_d_scene(row, v_type):
                type_d_events.append((s_num, elapsed_sec))
            prev_was_motion = True
            prev_motion_scene = s_num
            static_gap_since_motion = 0.0
        else:
            prev_was_motion = False
            if prev_motion_scene is not None:
                static_gap_since_motion += dur_sec

        # Optional audio column bounds check
        for speed_col in ("speed", "tts_speed"):
            raw_speed = str(row.get(speed_col) or "").strip()
            if raw_speed:
                try:
                    sp_val = float(raw_speed)
                except ValueError:
                    errors.append(
                        f"Scene {s_num}: v3 audio violation — non-numeric {speed_col}='{raw_speed}' "
                        f"(expected [{speed_min}, {speed_max}])"
                    )
                else:
                    if sp_val < speed_min or sp_val > speed_max:
                        errors.append(
                            f"Scene {s_num}: v3 audio violation — {speed_col}={sp_val} outside "
                            f"bounds [{speed_min}, {speed_max}]"
                        )

        for exag_col in ("exaggeration", "tts_exaggeration"):
            raw_exag = str(row.get(exag_col) or "").strip()
            if raw_exag:
                try:
                    ex_val = float(raw_exag)
                except ValueError:
                    errors.append(
                        f"Scene {s_num}: v3 audio violation — non-numeric {exag_col}='{raw_exag}' "
                        f"(expected [{exag_min}, {exag_max}])"
                    )
                else:
                    if ex_val < exag_min or ex_val > exag_max:
                        errors.append(
                            f"Scene {s_num}: v3 audio violation — {exag_col}={ex_val} outside "
                            f"bounds [{exag_min}, {exag_max}]"
                        )

        elapsed_sec += dur_sec

    if len(type_d_events) > max_type_d:
        errors.append(
            f"v3 motion violation — Type D comparison card count ({len(type_d_events)}) "
            f"exceeds max_per_episode ({max_type_d})"
        )
    for idx in range(1, len(type_d_events)):
        prev_s, prev_t = type_d_events[idx - 1]
        curr_s, curr_t = type_d_events[idx]
        gap = curr_t - prev_t
        if gap < type_d_min_gap_sec:
            errors.append(
                f"Scene {curr_s}: v3 motion violation — Type D gap {gap:.1f}s since Scene {prev_s} "
                f"is below type_d_min_gap_sec ({type_d_min_gap_sec:.0f}s)"
            )

    if rows:
        final_count = max(1, math.ceil(len(rows) * 0.15))
        final_rows = rows[-final_count:]
        for s_num, row, _has_mc, _v_type in final_rows:
            narr_low = sanitize_text(row.get("narration_part", "")).lower()
            for cue in closing_cues:
                cue_norm = str(cue).strip().lower()
                if cue_norm and re.search(rf"\b{re.escape(cue_norm)}\b", narr_low):
                    errors.append(
                        f"Scene {s_num}: v3 Act-3 violation — banned verbal closing cue '{cue}' "
                        "in final 15% of scenes"
                    )


def load_v2_motion_constraints():
    """Load locked v2 motion archetypes and label_short word cap from config/motion_tokens.json."""
    allowed = V2_ALLOWED_MOTION_ARCHETYPES
    max_words = V2_LABEL_SHORT_MAX_WORDS
    if MOTION_TOKENS_PATH.is_file():
        try:
            data = json.loads(MOTION_TOKENS_PATH.read_text(encoding="utf-8"))
            constraints = data.get("constraints", {}) if isinstance(data, dict) else {}
            raw_allowed = constraints.get("allowed_archetypes")
            if isinstance(raw_allowed, list) and raw_allowed:
                allowed = tuple(str(x).strip().lower() for x in raw_allowed if str(x).strip())
            raw_max = constraints.get("label_short_max_words")
            if isinstance(raw_max, int) and raw_max > 0:
                max_words = raw_max
        except (OSError, json.JSONDecodeError):
            pass
    return allowed, max_words


def validate_v2_motion_row(
    s_num: int,
    norm_v2: dict,
    v_type: str,
    allowed_archetypes: tuple,
    max_label_words: int,
    errors: list,
    force_v2: bool = False,
) -> bool:
    """
    Validate v2 motion_archetype and label_short caps on v2 rows/episodes.
    Returns True if this row is a v2 motion scene (for strict v2 HTML URL checks).
    """
    is_v2_row = norm_v2.get("schema_version") == "v2" or force_v2
    if not is_v2_row:
        return False

    spec = norm_v2.get("motion_spec") or {}
    archetype = str(spec.get("motion_archetype") or "").strip().lower()
    label_short = str(spec.get("label_short") or "").strip()

    if v_type == "motion":
        if not archetype:
            errors.append(
                f"Scene {s_num}: v2 motion scene missing required motion_archetype "
                f"(allowed: {list(allowed_archetypes)})"
            )
        elif archetype not in allowed_archetypes:
            errors.append(
                f"Scene {s_num}: invalid v2 motion_archetype '{archetype}' "
                f"(allowed: {list(allowed_archetypes)})"
            )
    elif archetype and archetype not in allowed_archetypes:
        errors.append(
            f"Scene {s_num}: invalid v2 motion_archetype '{archetype}' "
            f"(allowed: {list(allowed_archetypes)})"
        )

    if label_short:
        wc = len(label_short.split())
        if wc > max_label_words:
            errors.append(
                f"Scene {s_num}: v2 label_short has {wc} words "
                f"(exceeds max {max_label_words} words; target 3-6)"
            )

    return v_type == "motion"


def validate_motion_files(ep_dir: Path, rows: list, record_issue, v2_scene_nums=None) -> None:
    """Validate motion/motion_NNN.html existence, window.renderFrame export, and zero external CDN links."""
    motion_dir = ep_dir / "motion"
    v2_scenes = set(v2_scene_nums) if v2_scene_nums else set()
    for s_num, _row, _has_mc, v_type in rows:
        if v_type != "motion":
            continue
        html_path = motion_dir / f"motion_{s_num:03d}.html"
        if not html_path.exists():
            record_issue(
                f"Motion Scene {s_num}: missing required self-contained HTML file '{html_path.relative_to(ep_dir)}'"
            )
            continue
        try:
            html_text = html_path.read_text(encoding="utf-8")
        except OSError as exc:
            record_issue(f"Motion Scene {s_num}: could not read '{html_path.name}' ({exc})")
            continue
        if not MOTION_RENDER_FRAME_RE.search(html_text):
            record_issue(
                f"Motion Scene {s_num}: '{html_path.name}' is missing required deterministic 'window.renderFrame' function"
            )
        cdn_match = MOTION_EXTERNAL_CDN_RE.search(html_text)
        if cdn_match:
            record_issue(
                f"Motion Scene {s_num}: '{html_path.name}' references an external CDN/URL "
                f"('{sanitize_text(cdn_match.group(0))[:80]}') — motion HTML must be 100% offline/self-contained"
            )
        is_v2_html = (s_num in v2_scenes) or ('data-schema-version="v2"' in html_text)
        if is_v2_html and not cdn_match:
            ext_match = MOTION_V2_EXTERNAL_URL_RE.search(html_text)
            if ext_match:
                record_issue(
                    f"Motion Scene {s_num}: v2 '{html_path.name}' contains external URL "
                    f"('{sanitize_text(ext_match.group(0))[:80]}') — v2 motion HTML must contain zero http:// or https:// links"
                )


def validate_intro_and_visual_locks(
    ep_dir: Path,
    bible: dict,
    rows: list,
    record_issue,
    record_static_issue=None,
    record_midroll_cta_issue=None,
) -> None:
    """Validate 0:00-0:20 pacing, global >=4.0s static hold ban, intro+mid-roll subscribe ban, Scene 1 bumper ban, and visual locks."""
    if record_static_issue is None:
        record_static_issue = record_issue
    if record_midroll_cta_issue is None:
        record_midroll_cta_issue = record_static_issue
    elapsed_sec = 0.0
    scene1_row = None
    total_scenes = len(rows)
    end_cta_scenes = []

    for s_num, row, _has_mc, v_type in rows:
        narr = row.get("narration_part", "")
        v_prompt = row.get("visual_prompt", "")
        pause_ms = row.get("pause_ms", "0")
        tts_rate = row.get("tts_rate", "+6%")
        cam = row.get("camera_motion", "static")
        dur_sec = estimate_scene_duration_sec(row, narr, pause_ms, tts_rate)
        scene_start = elapsed_sec
        elapsed_sec += dur_sec

        if s_num == 1:
            scene1_row = row
            for tag, pat in SCENE1_BUMPER_PATTERNS:
                if pat.search(v_prompt) or pat.search(narr):
                    record_issue(
                        f"Intro Scene 1: forbidden logo/bumper cue ('{tag}') detected — "
                        "ban logo animations and brand bumpers at 0:00"
                    )

        if scene_start < INTRO_FAST_WINDOW_SEC:
            if dur_sec > INTRO_MAX_SCENE_SEC and not is_scene_flagged_microcut_or_motion(row, v_type, cam, v_prompt):
                record_issue(
                    f"Intro Scene {s_num} ({scene_start:.1f}s): estimated duration {dur_sec:.2f}s exceeds "
                    f"{INTRO_MAX_SCENE_SEC:.1f}s 0:00-0:20 pre-fullscreen pacing limit "
                    "(trim sentence, set visual_type='motion', or flag micro_cut=true / static_punch)"
                )

        if dur_sec >= GLOBAL_MAX_STATIC_HOLD_SEC and not has_motion_or_cut_directive(row, v_type, cam, v_prompt):
            record_static_issue(
                f"Scene {s_num} ({scene_start:.1f}s): estimated duration {dur_sec:.2f}s violates global "
                f">={GLOBAL_MAX_STATIC_HOLD_SEC:.1f}s static hold ban "
                "(split scene, set non-static camera_motion, set visual_type='motion', or flag micro_cut=true)"
            )

        matched_cta_tags = [tag for tag, pat in SUBSCRIBE_PITCH_PATTERNS if pat.search(narr)]
        if matched_cta_tags:
            if scene_start < INTRO_NO_CTA_WINDOW_SEC:
                for tag in matched_cta_tags:
                    record_issue(
                        f"Intro Scene {s_num} ({scene_start:.1f}s): forbidden 0:00-0:30 subscribe/CTA pitch "
                        f"('{tag}') — subscribe CTA is permitted ONLY at the very end after the final payoff/twist"
                    )
            elif total_scenes > 2 and s_num <= total_scenes - 2:
                for tag in matched_cta_tags:
                    record_midroll_cta_issue(
                        f"Mid-Roll Scene {s_num} ({scene_start:.1f}s): forbidden mid-roll subscribe/CTA pitch "
                        f"('{tag}') — subscribe CTA is permitted ONLY at the very end (final 1-2 scenes, max 1 line)"
                    )
            else:
                end_cta_scenes.append(s_num)

    if len(end_cta_scenes) > 1:
        record_midroll_cta_issue(
            f"End CTA Scenes {end_cta_scenes}: at most ONE brief end-only subscribe CTA sentence is permitted"
        )

    # Optional visual callback & guillotine continuity tracking checks (if present in bible)
    if bible.get("pending_visual_callback") is True:
        cb_scene = bible.get("visual_callback_scene")
        if not isinstance(cb_scene, int) or cb_scene <= 3 or cb_scene > len(rows):
            record_issue(
                "03_story_bible.json: pending_visual_callback=true requires a valid later "
                "'visual_callback_scene' (>3) to prevent 'Cat in a Wig' viewer betrayal"
            )

    if "guillotine_open_loop" in bible and bible["guillotine_open_loop"]:
        g_obj = bible["guillotine_open_loop"]
        if isinstance(g_obj, dict):
            res_scene = g_obj.get("resolved_scene") or g_obj.get("callback_scene")
            if not isinstance(res_scene, int) or res_scene <= 5 or res_scene > len(rows):
                record_issue(
                    "03_story_bible.json: guillotine_open_loop requires a valid later "
                    "'resolved_scene' (>5) in Quest 2/3"
                )

    # Optional packaging visual lock & 90% click confidence checks (only when fields are present)
    scene1_text = ""
    if scene1_row is not None:
        scene1_text = f"{scene1_row.get('visual_prompt', '')} {scene1_row.get('lighting', '')}"
    scene1_keywords = extract_packaging_keywords(scene1_text)

    for label, lock_fields in collect_optional_packaging_locks(ep_dir, bible):
        for key, raw_val in lock_fields.items():
            val_str = _stringify_lock_value(raw_val)
            if val_str.lower() in EMPTY_FIELD_PLACEHOLDERS:
                record_issue(f"Packaging Visual Lock ({label}): optional field '{key}' is empty/placeholder")

        present_visual_keys = [k for k in VISUAL_LOCK_KEYS if k in lock_fields]
        if present_visual_keys:
            missing_visual = [k for k in VISUAL_LOCK_KEYS if k not in lock_fields]
            if missing_visual:
                record_issue(
                    f"Packaging Visual Lock ({label}): partial Thumbnail-to-Scene-1 handoff missing {missing_visual}"
                )

        if scene1_row is not None:
            for key in ("thumb_primary_subject", "thumb_key_prop"):
                if key in lock_fields:
                    val_str = _stringify_lock_value(lock_fields[key])
                    kws = extract_packaging_keywords(val_str)
                    if kws and not (kws & scene1_keywords):
                        record_issue(
                            f"Packaging Visual Lock ({label}): Scene 1 visual_prompt does not mirror "
                            f"{key} ('{val_str}')"
                        )
            if "thumb_color_palette" in lock_fields:
                palette_str = HEX_COLOR_RE.sub(" ", _stringify_lock_value(lock_fields["thumb_color_palette"]))
                palette_kws = extract_packaging_keywords(palette_str)
                if palette_kws and not (palette_kws & scene1_keywords):
                    record_issue(
                        f"Packaging Visual Lock ({label}): Scene 1 visual_prompt/lighting does not mirror "
                        f"thumb_color_palette ('{_stringify_lock_value(lock_fields['thumb_color_palette'])}')"
                    )


def expected_lighting(scene_num: int, timeline: list):
    for block in timeline:
        if block["start_scene"] <= scene_num <= block["end_scene"]:
            return block["lighting"].strip().lower()
    return None


def find_policy_matches(text: str) -> list:
    if not text:
        return []
    cleaned = SAFETY_FOOTER_RE.sub("", text)
    return [term for term, pattern in POLICY_PATTERNS if pattern.search(cleaned)]


def scan_bible_policy(obj, path: str = "") -> list:
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            sub_path = f"{path}.{k}" if path else str(k)
            hits.extend(scan_bible_policy(v, sub_path))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(scan_bible_policy(v, f"{path}[{i}]"))
    elif isinstance(obj, str):
        for term in find_policy_matches(obj):
            hits.append((path, term))
    return hits


def validate_flow_batch_scenes(
    ep_dir: Path,
    expected_scene_nums: list,
    errors: list,
    expected_scene_bodies: dict = None,
) -> None:
    """Validate flow_batch_scenes.txt for ep04+ (exact static SCENE NNN headers, clean bodies matching 05_scene_prompts.md, zero GRID 00*/SCENE 000*)."""
    batch_path = ep_dir / FLOW_BATCH_SCENES_FILENAME
    if not batch_path.exists():
        errors.append(
            f"{FLOW_BATCH_SCENES_FILENAME}: missing required Google Flow batch file for ep04+ "
            f"(run: python3 scripts/build_flow_batch.py {ep_dir})"
        )
        return

    try:
        content = batch_path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"{FLOW_BATCH_SCENES_FILENAME}: could not read file ({exc})")
        return

    if not content.strip():
        errors.append(f"{FLOW_BATCH_SCENES_FILENAME}: file is empty")
        return

    preamble_lines = []
    sections = []
    current_raw = None
    current_token = None
    current_body = []
    found_zero_or_grid_header = False

    for line in content.splitlines():
        grid_m = FLOW_GRID_HEADER_ANY_RE.match(line)
        if grid_m:
            found_zero_or_grid_header = True
            errors.append(
                f"{FLOW_BATCH_SCENES_FILENAME}: forbidden grid header '{line.strip()}' found "
                "(must use standalone '--- SCENE NNN ---' headers and exclude Grid 00 / 00B–00Z)"
            )
            continue
        header_m = FLOW_SCENE_HEADER_ANY_RE.match(line)
        if header_m:
            if current_raw is not None:
                sections.append((current_raw, current_token, current_body))
            current_raw = line
            current_token = header_m.group(1)
            current_body = []
            continue
        if current_raw is None:
            preamble_lines.append(line)
        else:
            current_body.append(line)

    if current_raw is not None:
        sections.append((current_raw, current_token, current_body))

    if any(line.strip() for line in preamble_lines):
        errors.append(
            f"{FLOW_BATCH_SCENES_FILENAME}: unexpected content before first '--- SCENE NNN ---' header"
        )

    scene_tokens = []
    parsed_bodies = {}
    for raw_header, token, body_lines in sections:
        if FLOW_SCENE_ZERO_TOKEN_RE.match(token):
            found_zero_or_grid_header = True
            errors.append(
                f"{FLOW_BATCH_SCENES_FILENAME}: forbidden character reference/zero header "
                f"'{raw_header.strip()}' found (must exclude Grid 00 / 00B–00Z and Scene 000*)"
            )
            continue

        strict_m = FLOW_SCENE_HEADER_STRICT_RE.match(raw_header)
        if not strict_m:
            errors.append(
                f"{FLOW_BATCH_SCENES_FILENAME}: malformed scene header '{raw_header.strip()}' "
                "(expected exact '--- SCENE NNN ---' 3-digit zero-padded format)"
            )

        body_text = "\n".join(body_lines).strip()
        if not body_text:
            errors.append(
                f"{FLOW_BATCH_SCENES_FILENAME}: empty prompt body under header '{raw_header.strip()}'"
            )
        else:
            if any(FLOW_FENCE_LINE_RE.match(b_line) for b_line in body_lines):
                errors.append(
                    f"{FLOW_BATCH_SCENES_FILENAME}: leftover Markdown code fence inside '{raw_header.strip()}' prompt body"
                )
            if any(FLOW_MD_HEADING_LINE_RE.match(b_line) for b_line in body_lines):
                errors.append(
                    f"{FLOW_BATCH_SCENES_FILENAME}: leftover Markdown heading inside '{raw_header.strip()}' prompt body"
                )

        norm_tok = strict_m.group(1) if strict_m else token
        scene_tokens.append(norm_tok)
        parsed_bodies[norm_tok] = body_text

    if not found_zero_or_grid_header and FLOW_SCENE_ZERO_LEAK_RE.search(content):
        errors.append(
            f"{FLOW_BATCH_SCENES_FILENAME}: forbidden 'GRID 00*' / 'SCENE 000*' character reference entry detected"
        )

    expected_tokens = [f"{s_num:03d}" for s_num in expected_scene_nums]
    if scene_tokens != expected_tokens:
        if expected_tokens:
            exp_desc = (
                f"{len(expected_tokens)} static scene headers "
                f"'--- SCENE {expected_tokens[0]} ---'..'--- SCENE {expected_tokens[-1]} ---'"
            )
        else:
            exp_desc = "0 standalone scene headers"
        first_diff = ""
        for idx, (exp_t, got_t) in enumerate(zip(expected_tokens, scene_tokens), start=1):
            if exp_t != got_t:
                first_diff = f"; first mismatch at position {idx}: expected '{exp_t}', got '{got_t}'"
                break
        preview = scene_tokens[:10]
        suffix = "..." if len(scene_tokens) > 10 else ""
        errors.append(
            f"{FLOW_BATCH_SCENES_FILENAME}: scene header sequence mismatch "
            f"(expected {exp_desc}, got {len(scene_tokens)}: {preview}{suffix}{first_diff})"
        )
    elif expected_scene_bodies:
        stale_scenes = [
            tok for tok in expected_tokens
            if parsed_bodies.get(tok, "").strip() != expected_scene_bodies.get(tok, "").strip()
        ]
        if stale_scenes:
            preview_stale = ", ".join(f"SCENE {tok}" for tok in stale_scenes[:5])
            more = f" (+{len(stale_scenes) - 5} more)" if len(stale_scenes) > 5 else ""
            errors.append(
                f"{FLOW_BATCH_SCENES_FILENAME}: prompt body out of sync with compiled 05_scene_prompts.md "
                f"for {preview_stale}{more} (re-run: python3 scripts/build_flow_batch.py {ep_dir})"
            )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=(
            "Validate episode story bible, scenes CSV, and thumbnail prompts, and compile "
            "standalone 16:9 scene prompts (ep04+) or legacy 2x2 storyboard grids (ep01-ep03)."
        )
    )
    parser.add_argument(
        "episode_dir",
        help="Path to episode folder (e.g. episodes/ep04_topic) or standalone thumbnail prompt .md file",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Read-only validation mode: run all checks without modifying 04_scenes.csv or compiling 05_scene_prompts.md / 05_2x2_grids.md.",
    )
    parser.add_argument(
        "--strict-intro",
        action="store_true",
        help="Enforce intro pacing, global >=4.0s static hold ban, intro+mid-roll subscribe ban, Scene 1 logo/bumper ban, and visual lock checks as ERRORs.",
    )
    parser.add_argument(
        "--strict-thumbnails",
        action="store_true",
        help="Enforce 7-trick Google Flow thumbnail prompt QA checks on 06_thumbnail_prompt.md as ERRORs (auto-enabled for ep03+ and standalone .md files).",
    )
    parser.add_argument(
        "--legacy",
        action="store_true",
        help="Downgrade pre-hardening checks (00_packaging_lock.json, intro pacing, >=4.0s static holds, thumbnails, missing secondary char handles) to warnings and compile legacy 2x2 grids.",
    )
    return parser.parse_args(argv)


def main():
    args = parse_args()

    ep_dir = Path(args.episode_dir)
    if ep_dir.is_file() and ep_dir.suffix.lower() == ".md":
        sibling_bible = {}
        sibling_bible_path = ep_dir.parent / "03_story_bible.json"
        if sibling_bible_path.exists():
            try:
                sibling_bible = json.loads(sibling_bible_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                sibling_bible = {}
        ep_num_md = detect_episode_number(ep_dir.parent, sibling_bible)
        strict_ep06_md = bool(not args.legacy and ep_num_md is not None and ep_num_md >= 6)
        errors = []
        variant_count = validate_thumbnail_prompts(
            ep_dir, ep_dir.parent, sibling_bible, errors.append, strict_ep06=strict_ep06_md
        )
        print(f"=== THUMBNAIL PROMPT VALIDATION REPORT ({ep_dir.name}) | Mode: STRICT ===")
        print(f"Variants parsed: {variant_count}")
        if errors:
            print(f"\nERRORS ({len(errors)}):")
            for e in errors:
                print("  -", e)
            print(f"\nSTATUS: FAIL ({len(errors)} errors)")
            sys.exit(2)
        print("\nSTATUS: PASS (0 errors)")
        return

    story_path = ep_dir / "02_story_final.md"
    bible_path = ep_dir / "03_story_bible.json"
    csv_path = ep_dir / "04_scenes.csv"
    grids_out = ep_dir / "05_2x2_grids.md"
    scenes_out = ep_dir / "05_scene_prompts.md"

    for p in (story_path, bible_path, csv_path):
        if not p.exists():
            print(f"[ERROR] Missing required file: {p}")
            sys.exit(1)

    story_text = story_path.read_text(encoding="utf-8")
    bible = json.loads(bible_path.read_text(encoding="utf-8"))

    style_lock = sanitize_text(
        bible.get("style_lock", "2D minimalist stick-figure explainer illustration, crisp black ink outlines, flat muted colors")
    )
    char_ref_handle = sanitize_text(str(bible.get("character_ref_handle") or ""))
    forbidden = [w.strip().lower() for w in bible.get("forbidden_anachronisms", []) if w.strip()]
    timeline = bible.get("lighting_timeline", [])

    ep_num = detect_episode_number(ep_dir, bible)
    legacy_mode = bool(args.legacy)
    check_only = bool(args.check)
    strict_packaging = bool(not legacy_mode and (ep_num is None or ep_num >= 3))
    strict_intro = bool(not legacy_mode and (args.strict_intro or ep_num is None or ep_num >= 3))
    strict_static_hold = bool(not legacy_mode and (args.strict_intro or ep_num is None or ep_num >= 4))
    strict_thumbnails = bool(not legacy_mode and (args.strict_thumbnails or ep_num is None or ep_num >= 3))
    strict_char_refs = bool(not legacy_mode and (ep_num is None or ep_num >= 4))
    strict_ep06 = bool(not legacy_mode and (ep_num is None or ep_num >= 6))
    strict_ep07 = bool(not legacy_mode and (ep_num is None or ep_num >= 7))
    single_scene_mode = bool(not legacy_mode and (ep_num is None or int(ep_num) >= 4))
    require_flow_batch = single_scene_mode

    errors, warnings, rows = [], [], []
    fatal_csv_errors = False
    locked_prefs = load_locked_preferences(warnings)
    locked_min_ep = parse_locked_min_episode(locked_prefs)
    strict_ep08 = bool(not legacy_mode and (ep_num is None or ep_num >= locked_min_ep))
    global_cast = load_global_cast(warnings)
    global_blueprints = load_global_blueprints(warnings)

    record_packaging_issue = errors.append if strict_packaging else warnings.append
    validate_packaging_lock_file(ep_dir, record_packaging_issue)

    if not char_ref_handle:
        errors.append("03_story_bible.json: missing required field 'character_ref_handle' (expected '@CHAR_REF')")
    elif char_ref_handle != "@CHAR_REF":
        warnings.append(f"03_story_bible.json: character_ref_handle is '{char_ref_handle}' (expected '@CHAR_REF')")

    ref_handle = char_ref_handle or "@CHAR_REF"
    protag_cast_entry = global_cast.get(ref_handle.upper()) if global_cast else None
    protag_name = (
        sanitize_text(str(protag_cast_entry.get("name") or ""))
        if isinstance(protag_cast_entry, dict)
        else ("Sam" if ref_handle.upper() == "@CHAR_REF" else "")
    )
    char_sheet_prompt, _protag_src = resolve_character_ref_prompt(bible, ref_handle, global_cast)
    if not char_sheet_prompt:
        errors.append(
            "03_story_bible.json: missing required field 'character_sheet_prompt' "
            "(and no fallback in config/character_cast.json)"
        )

    for field_path, term in scan_bible_policy(bible):
        errors.append(
            f"03_story_bible.json ({field_path}): policy trigger word '{term}' — "
            "rewrite using PG-13 cartoon/explainer metaphors"
        )

    required_cols = {
        "global_scene_number", "narration_part", "visual_prompt",
        "has_main_character", "lighting", "pause_ms", "tts_rate", "sfx_tag", "camera_motion"
    }
    default_v_type = "scene" if single_scene_mode else "grid"

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        orig_fieldnames = list(reader.fieldnames or [])
        field_set = set(orig_fieldnames)
        missing_cols = required_cols - field_set
        if missing_cols:
            print(f"[ERROR] CSV missing columns: {sorted(missing_cols)}")
            sys.exit(1)
        has_visual_type = "visual_type" in field_set
        has_v2_cols = any(c in field_set for c in V2_OPTIONAL_COLUMNS)
        v2_allowed_archetypes, v2_max_label_words = load_v2_motion_constraints()
        ep_has_v2 = False
        norm_v2_by_scene = {}
        char_cols = [c for c in SECONDARY_CHAR_CSV_COLS if c in field_set]
        bg_cols = [c for c in BG_HUMAN_CSV_COLS if c in field_set]

        seen_nums, seen_narr = set(), {}

        for idx, row in enumerate(reader, start=1):
            raw_num = (row.get("global_scene_number") or "").strip()
            if not raw_num.isdigit():
                errors.append(f"Row {idx}: invalid global_scene_number '{raw_num}'")
                fatal_csv_errors = True
                continue
            s_num = int(raw_num)
            if s_num in seen_nums:
                errors.append(f"Scene {s_num}: duplicate global_scene_number")
                fatal_csv_errors = True
            seen_nums.add(s_num)

            if has_v2_cols:
                try:
                    norm_v2 = normalize_scene_row(row, default_visual_type=default_v_type, strict=False)
                    norm_v2_by_scene[s_num] = norm_v2
                    if norm_v2.get("schema_version") == "v2":
                        ep_has_v2 = True
                    for v2_err in norm_v2.get("v2_validation_errors", []):
                        errors.append(v2_err)
                except ValueError as exc:
                    errors.append(str(exc))

            narr = sanitize_text(row.get("narration_part", ""))
            v_prompt = sanitize_text(row.get("visual_prompt", ""))
            has_mc = str(row.get("has_main_character", "false")).strip().lower() in {"true", "1", "yes"}
            lighting = sanitize_text(row.get("lighting", "")).lower()
            pause_ms = (row.get("pause_ms") or "0").strip()
            tts_rate = (row.get("tts_rate") or "+6%").strip()
            sfx_tag = (row.get("sfx_tag") or "none").strip().lower()
            cam = (row.get("camera_motion") or "static").strip().lower()
            if has_visual_type:
                v_type = (row.get("visual_type") or "").strip().lower() or default_v_type
            else:
                v_type = default_v_type

            if not narr:
                errors.append(f"Scene {s_num}: empty narration_part")
                fatal_csv_errors = True
            else:
                norm_n = normalize_for_compare(narr)
                if norm_n in seen_narr:
                    errors.append(f"Scene {s_num}: duplicate narration (same as Scene {seen_narr[norm_n]})")
                seen_narr[norm_n] = s_num
                wc = len(narr.split())
                if wc < 3 or wc > 15:
                    warnings.append(f"Scene {s_num}: word count = {wc} (target 6-14)")

            prompt_low = v_prompt.lower()
            for bad in forbidden:
                if re.search(rf"\b{re.escape(bad)}\b", prompt_low):
                    errors.append(f"Scene {s_num}: forbidden anachronism '{bad}' in visual_prompt")

            for term in find_policy_matches(v_prompt):
                errors.append(
                    f"Scene {s_num}: policy trigger word '{term}' in visual_prompt — "
                    "rewrite using PG-13 cartoon/explainer metaphors"
                )

            prompt_char_tokens = set(CHAR_REF_TOKEN_RE.findall(v_prompt))
            prompt_char_tokens_low = {tok.lower() for tok in prompt_char_tokens}
            if has_mc and ref_handle not in prompt_char_tokens:
                errors.append(
                    f"Scene {s_num}: has_main_character=true but '{ref_handle}' is missing from visual_prompt"
                )
            elif not has_mc and ref_handle.lower() in prompt_char_tokens_low:
                errors.append(
                    f"Scene {s_num}: has_main_character=false but '{ref_handle}' appears in visual_prompt"
                )
            elif strict_char_refs and not has_mc and protag_name and re.search(
                rf"\b{re.escape(protag_name)}\b", v_prompt, re.IGNORECASE
            ):
                errors.append(
                    f"Scene {s_num}: has_main_character=false but protagonist name '{protag_name}' "
                    f"appears in visual_prompt (set has_main_character=true with '{ref_handle}' or remove '{protag_name}')"
                )

            exp_light = expected_lighting(s_num, timeline)
            if exp_light and exp_light not in lighting and exp_light not in prompt_low:
                errors.append(f"Scene {s_num}: lighting mismatch (expected '{exp_light}', got '{lighting}')")

            if not pause_ms.isdigit() or int(pause_ms) > 2000:
                errors.append(f"Scene {s_num}: invalid pause_ms '{pause_ms}' (use 0-2000)")
            if not RATE_RE.match(tts_rate):
                errors.append(f"Scene {s_num}: invalid tts_rate '{tts_rate}' (e.g. +6%, +9%, +2%)")
            if sfx_tag not in VALID_SFX:
                warnings.append(f"Scene {s_num}: unknown sfx_tag '{sfx_tag}'")
            if cam not in VALID_CAMERA:
                errors.append(f"Scene {s_num}: invalid camera_motion '{cam}'")
            if has_visual_type and v_type not in VALID_VISUAL_TYPES:
                errors.append(f"Scene {s_num}: invalid visual_type '{v_type}' (use 'scene', 'grid', or 'motion')")
            elif v_type == "motion" and has_mc:
                warnings.append(
                    f"Scene {s_num}: visual_type='motion' has has_main_character=true (avoid @CHAR_REF in motion scenes)"
                )

            row.update({
                "narration_part": narr,
                "visual_prompt": v_prompt,
                "has_main_character": "true" if has_mc else "false",
                "lighting": lighting,
                "pause_ms": pause_ms,
                "tts_rate": tts_rate,
                "sfx_tag": sfx_tag,
                "camera_motion": cam,
            })
            if has_visual_type:
                row["visual_type"] = v_type
            rows.append((s_num, row, has_mc, v_type))

    rows.sort(key=lambda x: x[0])

    if [r[0] for r in rows] != list(range(1, len(rows) + 1)):
        errors.append(f"Scene numbering gap/mismatch: expected 1..{len(rows)}")
        fatal_csv_errors = True

    norm_story = normalize_for_compare(story_text)
    joined_narr = " ".join(r[1]["narration_part"] for r in rows)
    norm_joined = normalize_for_compare(joined_narr)
    if norm_story != norm_joined:
        s_words, c_words = set(norm_story.split()), set(norm_joined.split())
        errors.append(
            f"Story vs CSV mismatch (story={len(norm_story.split())}w, csv={len(norm_joined.split())}w). "
            f"Missing: {sorted(s_words - c_words)[:10]} | Extra: {sorted(c_words - s_words)[:10]}"
        )
        fatal_csv_errors = True
    story_nums = NUMERIC_TOKEN_RE.findall(sanitize_text(story_text))
    csv_nums = NUMERIC_TOKEN_RE.findall(joined_narr)
    if story_nums != csv_nums:
        diffs = [
            f"#{i + 1}: story='{a}' vs csv='{b}'"
            for i, (a, b) in enumerate(zip(story_nums, csv_nums))
            if a != b
        ]
        if len(story_nums) != len(csv_nums):
            diffs.append(f"count: story={len(story_nums)} vs csv={len(csv_nums)}")
        errors.append(
            f"Story vs CSV number mismatch ({'; '.join(diffs[:6])})"
        )

    blueprint_handles_set = {
        sanitize_text(str(meta.get("handle") or h))
        for h, meta in global_blueprints.items()
        if sanitize_text(str(meta.get("handle") or h))
    }

    record_char_issue = errors.append if strict_char_refs else warnings.append
    validate_character_refs(
        bible,
        rows,
        ref_handle,
        char_cols,
        errors,
        record_char_issue,
        global_cast,
        global_blueprints,
    )
    if strict_ep06:
        validate_ep06_rules(
            bible,
            rows,
            ref_handle,
            char_cols,
            bg_cols,
            global_cast,
            blueprint_handles_set,
            errors,
            warnings,
        )
        validate_facts_bank(errors)
        validate_ep06_outro_cliches(rows, errors)
        validate_ep06_ftc_disclosure(ep_dir, errors)
    rl_map = locked_prefs.get("red_lines") if isinstance(locked_prefs.get("red_lines"), dict) else {}
    rl5_cfg = rl_map.get("RL-5_english_level") if isinstance(rl_map.get("RL-5_english_level"), dict) else {}
    if strict_ep07:
        validate_ep07_density_and_repetition(story_text, errors)
        validate_ep07_tts_currency(story_text, rows, errors)
        validate_ep07_percentage_equations(story_text, ep_dir, errors)
        validate_ep07_motion_bar_charts(ep_dir, errors)
        if (not strict_ep08) or (not bool(locked_prefs.get("allow_arbitrary_dollar_figures", False))):
            validate_ep07_no_assumed_viewer_dollars(ep_dir, story_text, rows, errors)
        if (not strict_ep08) or str(locked_prefs.get("target_english_level", "B1")).strip().upper() == "B1":
            validate_ep07_b1_plain_english(
                story_text,
                rows,
                errors,
                max_words_per_sentence=rl5_cfg.get("max_words_per_sentence") if strict_ep08 else None,
                max_commas_per_sentence=rl5_cfg.get("max_commas_per_sentence") if strict_ep08 else None,
            )
    if strict_ep08:
        validate_ep08_locked_preferences(ep_dir, bible, rows, locked_prefs, errors)
        validate_ep08_opening_cliches(story_text, errors)

    qg_cfg = locked_prefs.get("quality_gates") if isinstance(locked_prefs.get("quality_gates"), dict) else {}
    qg_min_ep = parse_locked_min_episode({"applies_from_episode": qg_cfg.get("applies_from_episode", "ep08")})
    qg_grandfathered = {
        str(x).strip().lower()
        for x in (qg_cfg.get("grandfathered_episodes") or ["ep08_fake_discount_trap"])
        if str(x).strip()
    }
    is_qg_grandfathered = (
        ep_dir.name.strip().lower() in qg_grandfathered
        or str(bible.get("episode_id") or "").strip().lower() in qg_grandfathered
    )
    strict_narration_qg = bool(
        not legacy_mode and (ep_num is None or ep_num >= qg_min_ep) and not is_qg_grandfathered
    )
    if strict_narration_qg:
        validate_ep08_narration_quality_gates(rows, locked_prefs, global_cast, errors, warnings)

    v2_motion_scenes = set()
    if ep_has_v2:
        for s_num, _row, _has_mc, v_type in rows:
            norm_v2 = norm_v2_by_scene.get(s_num, {"schema_version": "v2", "motion_spec": {}})
            if validate_v2_motion_row(
                s_num,
                norm_v2,
                v_type,
                v2_allowed_archetypes,
                v2_max_label_words,
                errors,
                force_v2=True,
            ):
                v2_motion_scenes.add(s_num)

    motion_specs = load_motion_specs(warnings)
    audio_specs = load_audio_specs(warnings)
    v3_enforce_cfg = (
        motion_specs.get("validation_enforcement")
        if isinstance(motion_specs.get("validation_enforcement"), dict)
        else {}
    )
    v3_min_schema = int(v3_enforce_cfg.get("strict_error_min_schema_version", 3))
    if episode_declares_v3(bible, rows, norm_v2_by_scene, min_ver=v3_min_schema):
        validate_v3_specs(bible, rows, motion_specs, audio_specs, errors)

    record_motion_issue = errors.append if single_scene_mode else warnings.append
    validate_motion_files(ep_dir, rows, record_motion_issue, v2_scene_nums=v2_motion_scenes)

    fieldnames = [
        "global_scene_number", "narration_part", "visual_prompt",
        "has_main_character", "lighting", "pause_ms", "tts_rate", "sfx_tag", "camera_motion"
    ]
    if has_visual_type:
        fieldnames.append("visual_type")
    for col in orig_fieldnames:
        if col and col not in fieldnames:
            fieldnames.append(col)
    if not check_only and not fatal_csv_errors:
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            writer.writeheader()
            for _, r, _, _ in rows:
                writer.writerow({k: r.get(k, "") for k in fieldnames})

    static_rows = [(s_num, r, has_mc) for s_num, r, has_mc, v_type in rows if v_type in STATIC_VISUAL_TYPES]
    motion_count = sum(1 for _, _, _, v_type in rows if v_type == "motion")
    style_str = style_lock.rstrip(".")

    if single_scene_mode:
        used_blueprint_handles = sorted({
            tok
            for _s_num, r, _has_mc in static_rows
            for tok in CHAR_REF_TOKEN_RE.findall(r.get("visual_prompt", ""))
            if tok in blueprint_handles_set
        })
    else:
        used_blueprint_handles = []

    grid_00_blocks = build_grid_00_blocks(
        bible,
        ref_handle,
        char_sheet_prompt,
        global_cast,
        global_blueprints=global_blueprints,
        used_blueprint_handles=used_blueprint_handles,
    )

    scene_blocks = []
    expected_scene_bodies = {}
    grid_blocks = []

    if single_scene_mode:
        for s_num, r, has_mc in static_rows:
            scene_prompt = r["visual_prompt"]
            if has_mc and ref_handle not in set(CHAR_REF_TOKEN_RE.findall(scene_prompt)):
                scene_prompt = f"{ref_handle} {scene_prompt}"
            raw_handles = set(CHAR_REF_TOKEN_RE.findall(scene_prompt))
            scene_refs = (
                ([ref_handle] if ref_handle in raw_handles else [])
                + sorted(h for h in raw_handles if h != ref_handle)
            )
            cast_refs = [h for h in scene_refs if h not in blueprint_handles_set]
            blueprint_refs = [h for h in scene_refs if h in blueprint_handles_set]
            body_lines = []
            if cast_refs:
                refs_str = ", ".join(cast_refs)
                target_label = "the locked character" if len(cast_refs) == 1 else "the locked characters"
                body_lines.append(
                    f"CHARACTER REFERENCE: Strictly match {refs_str} for {target_label} "
                    "(identical head shape, face, proportions, and outfit from the reference sheet)."
                )
            if blueprint_refs:
                bp_str = ", ".join(blueprint_refs)
                if strict_ep06:
                    body_lines.append(
                        f"BACKGROUND CHARACTER BLUEPRINT: Strictly match {bp_str} stick-figure anatomy, "
                        "pure white round head and pure white skin, and thick uniform black ink outlines "
                        "for all unnamed/one-off humans, while freely adapting gender "
                        "(female = small simple minimalist nose; male = strictly no nose), hairstyle, "
                        "and fully clothed outfit to match the scene description "
                        f"(do NOT clone a blank mannequin and do NOT apply {bp_str} to locked named cast)."
                    )
                else:
                    body_lines.append(
                        f"BACKGROUND CHARACTER BLUEPRINT: Use {bp_str} ONLY as the 2D stick-figure anatomy, "
                        "head-shape, proportion, and ink line-weight template for unnamed/one-off characters — "
                        "adapt their gender, hairstyle, and outfit to match the scene description "
                        f"(do NOT clone a blank mannequin and do NOT apply {bp_str} to locked named cast)."
                    )
            skin_rule_suffix = (
                " Skin rule: ALL human characters MUST have pure white round heads and pure white skin "
                "(strictly NO realistic, tan, peach, beige, or brown skin tones)."
                if strict_ep06
                else ""
            )
            body_lines.append(
                "Create a single standalone 16:9 widescreen 2D illustration "
                "(ONE unified full-frame scene ONLY — NO split screen, NO multi-panel collage, "
                "NO 2x2 grid, NO borders, NO frames, NO dividers, NO text, NO labels, NO numbers). "
                f"Style: {style_str}. "
                "Facial rule: female characters MUST have a small simple nose; male characters MUST have NO nose."
                f"{skin_rule_suffix}"
            )
            body_lines.append("")
            body_lines.append(f"Scene {s_num} (Lighting: {r['lighting']}): {scene_prompt}")
            body_lines.append("")
            body_lines.append(SAFETY_FOOTER)

            expected_scene_bodies[f"{s_num:03d}"] = "\n".join(body_lines).strip()
            lines = [f"## Scene {s_num:03d}", "```text", *body_lines, "```", ""]
            scene_blocks.append("\n".join(lines))

        if not check_only and not fatal_csv_errors:
            scenes_out.write_text("\n".join(grid_00_blocks + scene_blocks), encoding="utf-8")

        if require_flow_batch:
            validate_flow_batch_scenes(
                ep_dir,
                [s_num for s_num, _, _ in static_rows],
                errors,
                expected_scene_bodies=expected_scene_bodies,
            )
    else:
        for g_idx in range(0, len(static_rows), GRID_SIZE):
            chunk = list(static_rows[g_idx:g_idx + GRID_SIZE])
            grid_num = g_idx // GRID_SIZE + 1
            any_mc = any(has_mc for _, _, has_mc in chunk)
            chunk_sec_refs = []
            for _, r, _ in chunk:
                for tok in CHAR_REF_TOKEN_RE.findall(r.get("visual_prompt", "")):
                    if tok != ref_handle and tok not in chunk_sec_refs:
                        chunk_sec_refs.append(tok)
            chunk_refs = ([ref_handle] if any_mc else []) + chunk_sec_refs
            scene_nums = [s_num for s_num, _, _ in chunk]
            if len(scene_nums) == 1 or scene_nums == list(range(scene_nums[0], scene_nums[-1] + 1)):
                scene_label = f"Scenes {scene_nums[0]}–{scene_nums[-1]}"
            else:
                scene_label = f"Scenes {', '.join(str(s) for s in scene_nums)}"
            lines = [
                f"## Grid {grid_num:02d} ({scene_label})",
                "```text",
            ]
            if chunk_refs:
                refs_str = ", ".join(chunk_refs)
                target_label = "the protagonist" if chunk_refs == [ref_handle] else "the locked characters"
                lines.append(
                    f"CHARACTER REFERENCE: Strictly match {refs_str} for {target_label} "
                    "(identical head shape, face, proportions, and outfit from the reference sheet)."
                )
            lines.append(
                f"Create a clean borderless 2x2 storyboard collage (4 equal 16:9 panels: Top-Left, Top-Right, Bottom-Left, Bottom-Right; edge-to-edge seamless layout, NO borders, NO frames, NO dividers, NO text, NO labels, NO numbers). Style: {style_str}."
            )
            lines.append("")
            for p_idx, (s_num, r, has_mc) in enumerate(chunk, start=1):
                pos = PANEL_POSITIONS[p_idx - 1]
                panel_prompt = r["visual_prompt"]
                if has_mc and ref_handle not in set(CHAR_REF_TOKEN_RE.findall(panel_prompt)):
                    panel_prompt = f"{ref_handle} {panel_prompt}"
                lines.append(f"Panel {p_idx} {pos} (Scene {s_num}, Lighting: {r['lighting']}): {panel_prompt}")
            while len(chunk) < GRID_SIZE:
                p_idx = len(chunk) + 1
                pos = PANEL_POSITIONS[p_idx - 1]
                lines.append(f"Panel {p_idx} {pos}: Solid matte dark neutral background, empty frame.")
                chunk.append((0, {}, False))
            lines.append("")
            lines.append(SAFETY_FOOTER)
            lines.append("```")
            lines.append("")
            grid_blocks.append("\n".join(lines))

        if not check_only and not fatal_csv_errors:
            grids_out.write_text("\n".join(grid_00_blocks + grid_blocks), encoding="utf-8")

    validate_packaging_metadata(ep_dir, bible, warnings)
    record_intro_issue = errors.append if strict_intro else warnings.append
    record_static_issue = errors.append if strict_static_hold else warnings.append
    validate_intro_and_visual_locks(
        ep_dir, bible, rows, record_intro_issue, record_static_issue, record_static_issue
    )

    thumb_path = ep_dir / "06_thumbnail_prompt.md"
    record_thumb_issue = errors.append if strict_thumbnails else warnings.append
    if thumb_path.exists():
        validate_thumbnail_prompts(
            thumb_path, ep_dir, bible, record_thumb_issue, strict_ep06=strict_ep06
        )
    elif args.strict_thumbnails:
        errors.append(f"Thumbnail Prompts: missing required file {thumb_path}")

    mode_label = "STRICT (ep03+ / --strict-intro)" if strict_intro else "LEGACY (warnings only)"
    static_label = "STRICT (ep04+ / --strict-intro)" if strict_static_hold else "LEGACY (warnings only)"
    thumb_mode_label = "STRICT (ep03+ / --strict-thumbnails)" if strict_thumbnails else "LEGACY (warnings only)"
    flow_batch_label = "STRICT (ep04+ standalone 16:9)" if require_flow_batch else "SKIPPED (ep01-03 / legacy)"
    ep06_label = "STRICT (ep06+)" if strict_ep06 else "SKIPPED (ep01-05 / legacy)"
    ep07_label = "STRICT (ep07+)" if strict_ep07 else "SKIPPED (ep01-06 / legacy)"
    ep08_label = f"STRICT (ep{locked_min_ep:02d}+)" if strict_ep08 else f"SKIPPED (ep01-{locked_min_ep - 1:02d} / legacy)"
    if strict_narration_qg:
        narration_qg_label = f"STRICT (ep{qg_min_ep:02d}+)"
    elif is_qg_grandfathered:
        narration_qg_label = f"GRANDFATHERED ({ep_dir.name})"
    else:
        narration_qg_label = f"SKIPPED (ep01-{qg_min_ep - 1:02d} / legacy)"
    write_label = "CHECK-ONLY (read-only)" if check_only else ("SKIPPED (fatal CSV errors)" if fatal_csv_errors else "WRITE")
    named_sheet_count = 1 + len(iter_secondary_characters(bible))
    if named_sheet_count > 1:
        last_suffix = secondary_grid_suffix(named_sheet_count - 1)
        named_label = f"Grid 00..00{last_suffix}"
    else:
        named_label = "Grid 00"
    bp_labels = [f"Grid 00{blueprint_grid_suffix(h)}" for h in used_blueprint_handles]
    if bp_labels:
        ref_summary = f"{named_label} + {' + '.join(bp_labels)} ({len(grid_00_blocks)} ref sheets)"
    elif named_sheet_count > 1:
        ref_summary = f"{named_label} ({len(grid_00_blocks)} ref sheets)"
    else:
        ref_summary = "Grid 00"
    print(
        f"=== VALIDATION REPORT ({ep_dir.name}) | Mode: {write_label} | Intro Gate: {mode_label} | "
        f"Static>=4s Gate: {static_label} | Thumbnail Gate: {thumb_mode_label} | "
        f"Flow Batch Gate: {flow_batch_label} | EP06+ Cast/BG/Skin Gate: {ep06_label} | "
        f"EP07+ Density/Repetition Gate: {ep07_label} | EP08+ Locked Prefs Gate: {ep08_label} | "
        f"EP08+ Opening Cliché Gate: {ep08_label} | "
        f"EP08+ Narration QG Gate: {narration_qg_label} ==="
    )
    if single_scene_mode:
        action_verb = "checked" if (check_only or fatal_csv_errors) else "generated"
        if motion_count:
            print(
                f"Total scenes: {len(rows)} (static={len(static_rows)}, motion={motion_count}) | "
                f"Ref sheets: {ref_summary} | "
                f"Standalone 16:9 scenes {action_verb}: {len(scene_blocks)} -> {scenes_out}"
            )
        else:
            print(
                f"Total scenes: {len(rows)} | Ref sheets: {ref_summary} | "
                f"Standalone 16:9 scenes {action_verb}: {len(scene_blocks)} -> {scenes_out}"
            )
    else:
        action_verb = "checked" if (check_only or fatal_csv_errors) else "generated"
        if motion_count:
            print(
                f"Total scenes: {len(rows)} (grid={len(static_rows)}, motion={motion_count}) | "
                f"Grids {action_verb}: {ref_summary} + {len(grid_blocks)} 2x2 grids -> {grids_out}"
            )
        else:
            print(f"Total scenes: {len(rows)} | Grids {action_verb}: {ref_summary} + {len(grid_blocks)} 2x2 grids -> {grids_out}")
    if warnings:
        print(f"\nWARNINGS ({len(warnings)}):")
        for w in warnings:
            print("  -", w)
    if errors:
        print(f"\nERRORS ({len(errors)}):")
        for e in errors:
            print("  -", e)
        print(f"\nSTATUS: FAIL ({len(errors)} errors)")
        sys.exit(2)
    print("\nSTATUS: PASS (0 errors)")


if __name__ == "__main__":
    main()