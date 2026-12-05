"""Kisan Mitra knowledge base + semantic search.

Every fact in knowledge/ becomes a short "document". Each document is turned into numbers
(an embedding) by the multilingual model paraphrase-multilingual-MiniLM-L12-v2, so a question
in English, Hindi or Marathi finds documents with the same meaning, whatever their language.

The embeddings are saved once in knowledge/index.npz (python build_index.py, on a PC) and committed.

That model needs about 1 GB of memory, too much for Streamlit Cloud, so the app does not load it:
only the farmer's question is embedded, by the same model in our own Hugging Face Space (embed_space/,
see kisan_embed.py). Keyword search (BM25) is used without EMBED_SPACE, or whenever the Space fails.
"""
import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

import kisan_embed

HERE = Path(__file__).parent
KB = HERE / "knowledge"
INDEX = KB / "index.npz"
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


# crop words a farmer may use (English / Hindi / Marathi) -> one crop key
CROP_WORDS = {
    "cotton": ["cotton", "kapas", "कपास", "कापूस", "कापसा", "कापसाव", "कपास"],
    "soybean": ["soybean", "soya", "सोयाबीन", "सोयाबिन"],
    "tur": ["tur", "toor", "arhar", "pigeon pea", "redgram", "red gram", "तूर", "तुर", "अरहर"],
    "gram": ["chickpea", "gram", "chana", "harbhara", "चना", "हरभरा", "चणा"],
    "wheat": ["wheat", "gehu", "गेहूं", "गेहूँ", "गहू", "गव्ह"],
    "orange": ["orange", "santra", "citrus", "mosambi", "संतरा", "संत्रा", "संत्र", "मोसंबी", "लिंबूवर्गीय"],
    "chilli": ["chilli", "chili", "mirchi", "मिर्च", "मिरची"],
    "onion": ["onion", "pyaz", "kanda", "प्याज", "कांदा", "कांद"],
    "tomato": ["tomato", "टमाटर", "टोमॅटो", "टोमाटो"],
    "potato": ["potato", "aloo", "आलू", "बटाटा", "बटाट"],
    "grape": ["grape", "angur", "draksh", "अंगूर", "द्राक्ष"],
    "maize": ["maize", "corn", "makka", "मक्का", "मका"],
    "paddy": ["paddy", "rice", "dhan", "धान", "भात", "चावल"],
    "capsicum": ["capsicum", "bell pepper", "shimla", "शिमला", "ढोबळी"],
    "apple": ["apple", "सेब", "सफरचंद"],
    "peach": ["peach", "आड़ू", "पीच"],
    "cherry": ["cherry", "चेरी"],
    "blueberry": ["blueberry", "ब्लूबेरी"],
    "raspberry": ["raspberry", "रास्पबेरी"],
    "strawberry": ["strawberry", "स्ट्रॉबेरी", "स्ट्रोबेरी"],
    "squash": ["squash", "pumpkin", "kaddu", "कद्दू", "भोपळा", "लौकी"],
}


# common farming words (Hindi / Marathi -> English): an English "gloss" of a Devanagari question
# is searched too, so Hindi/Marathi questions find English KCC notes even without the AI translator
GLOSS = {
    "खाद": "fertilizer", "खत": "fertilizer", "उर्वरक": "fertilizer", "मिट्टी": "soil", "माती": "soil", "जमीन": "soil land",
    "जाँच": "test", "जांच": "test", "परीक्षण": "test", "तपासणी": "test", "तपास": "test", "रोग": "disease", "बीमारी": "disease",
    "पत्ती": "leaf", "पत्तियों": "leaves", "पत्ते": "leaves", "पान": "leaf", "पाने": "leaves", "पानावर": "on leaf",
    "धब्बे": "spots", "धब्बा": "spot", "ठिपके": "spots", "ठिपक्यां": "spots", "जैविक": "organic", "सेंद्रिय": "organic",
    "छिड़काव": "spray", "फवारणी": "spray", "फवार": "spray", "कीट": "pest insect", "कीड": "pest", "इल्ली": "caterpillar larva",
    "अळी": "caterpillar larva", "बीज": "seed", "बियाणे": "seed", "बुवाई": "sowing", "पेरणी": "sowing", "सिंचाई": "irrigation water",
    "पाणी": "water", "पानी": "water", "इलाज": "treatment", "उपचार": "treatment", "उपाय": "remedy treatment", "दवा": "medicine pesticide",
    "औषध": "medicine pesticide", "पीला": "yellow", "पीली": "yellow", "पिवळ": "yellow", "लाल": "red reddening", "लाल्या": "red leaf reddening", "सूख": "drying", "वाळ": "drying wilting",
    "मुरझा": "wilting", "मुड़": "curl", "मुरड": "curl", "गुंडाळ": "curl", "फूल": "flower", "फुल": "flower", "फल": "fruit", "फळ": "fruit", "गिर": "drop", "गळ": "drop", "मौसम": "season weather",
    "हंगाम": "season", "बुरशी": "fungus", "फफूंद": "fungus", "खरपतवार": "weed", "तण": "weed", "कब": "when", "केव्हा": "when",
    "कौन": "which", "कोणते": "which", "कैसे": "how", "कसे": "how", "कशी": "how", "क्या": "what", "काय": "what", "कहाँ": "where", "कुठे": "where",
    "खरीद": "buy shop", "खरेदी": "buy shop", "दुकान": "shop", "किसान": "farmer", "शेतकरी": "farmer", "उत्पादन": "yield", "उत्पन्न": "yield",
}
CROP_EN = {"cotton": "cotton", "soybean": "soybean", "tur": "pigeon pea tur", "gram": "gram chickpea", "wheat": "wheat",
           "orange": "orange citrus", "chilli": "chilli", "onion": "onion", "tomato": "tomato", "potato": "potato", "grape": "grape",
           "maize": "maize corn", "paddy": "paddy rice", "capsicum": "capsicum bell pepper", "apple": "apple", "peach": "peach",
           "cherry": "cherry", "blueberry": "blueberry", "raspberry": "raspberry", "strawberry": "strawberry", "squash": "squash pumpkin"}


def gloss(text):
    """Rough English keywords for a Hindi/Marathi question (None for English questions)."""
    if not any("ऀ" <= ch <= "ॿ" for ch in text):
        return None
    words = [en for w, en in GLOSS.items() if w in text]
    crop = crop_of(text)
    if crop:
        words.insert(0, CROP_EN[crop])
    return " ".join(dict.fromkeys(words)) or None


def crop_of(text):
    """Which crop a text talks about (first match), or None."""
    low = text.lower()
    for crop, words in CROP_WORDS.items():
        if any(w in low for w in words):
            return crop
    return None


def _tr():
    return json.loads((HERE / "translations.json").read_text(encoding="utf-8"))


def _pretty(cls):
    crop, _, dis = cls.partition("___")
    return crop.replace("_", " ").replace(",", ""), dis.replace("_", " ").strip()


@lru_cache(maxsize=1)
def documents():
    """All knowledge as a list of dicts: id, kind (disease/guide/crop/kcc), title, text."""
    docs = []
    tr = _tr()
    facts = json.loads((KB / "disease_facts.json").read_text(encoding="utf-8"))
    import i18n
    for cls, f in facts.items():
        if cls.startswith("_"):
            continue
        crop, dis = _pretty(cls)
        names = {l: i18n.describe(cls, l) for l in ("en", "hi", "mr")}
        title = f"{names['en'][0]}: {names['en'][1] if not names['en'][2] else 'healthy'}"
        local = " | ".join(f"{n[0]} — {n[1]}" for n in (names["hi"], names["mr"]))
        text = (f"{title} ({local}). Symptoms: {f['symptoms']} Cause: {f['cause']} "
                f"Organic treatment: {f['organic']} Chemical treatment (type only): {f['chemical']} "
                f"Prevention: {f['prevention']} "
                f"Short advice: {tr['en']['treatments'].get(cls, '')} | हिंदी: {tr['hi']['treatments'].get(cls, '')} "
                f"| मराठी: {tr['mr']['treatments'].get(cls, '')}")
        docs.append({"id": f"disease:{cls}", "kind": "disease", "title": title, "text": text, "cls": cls,
                     "crop": crop_of(crop)})
    guide = json.loads((KB / "crop_guide.json").read_text(encoding="utf-8"))
    for t in guide["topics"]:
        docs.append({"id": f"guide:{t['id']}", "kind": "guide", "title": t["title"], "text": f"{t['title']}. {t['text']}"})
    for crop, text in guide["crops"].items():
        docs.append({"id": f"crop:{crop}", "kind": "crop", "title": f"{crop} — crop guide", "text": text,
                     "crop": crop_of(crop)})
    with open(KB / "kcc_maharashtra.jsonl", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            docs.append({"id": r["id"], "kind": "kcc",
                         "title": f"KCC {r['district']} {r['year']} — {r['crop']}: {r['q'][:70]}",
                         "text": f"Crop: {r['crop']}. Farmer asked: {r['q']} KCC answer: {r['a']}",
                         "crop": crop_of(r["crop"])})
    return docs


def _fingerprint(docs, model_name=MODEL_NAME):
    h = hashlib.sha1(model_name.encode())
    for d in docs:
        h.update(d["id"].encode()); h.update(d["text"].encode("utf-8"))
    return h.hexdigest()


# =====================================================================
# Three ways to search (see warm_up):
#   "space"   : question embedded by our Hugging Face Space, compared with the saved vectors (tiny memory)
#   "local"   : the same model on this computer (only if asked: ~1 GB extra memory)
#   "keyword" : simple keyword search (BM25) + farming glossary; always works
# =====================================================================
STATE = {"backend": "keyword", "status": "starting", "error": None, "progress": "", "memory_mb": None,
         "embed_model": None, "last_search": None}
_SPACE = {"name": None, "token": None}


def memory_limit_mb():
    """Memory this app may use (container limit on Streamlit Cloud, else the computer's RAM)."""
    for f in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            v = open(f).read().strip()
            if v.isdigit() and int(v) < 1 << 50:
                return int(v) // 1_000_000
        except Exception:
            pass
    try:
        import psutil
        return psutil.virtual_memory().total // 1_000_000
    except Exception:
        return None


# ---------- local multilingual model ----------
@lru_cache(maxsize=1)
def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME, device="cpu")


def embed(texts, batch_size=64, show=False):
    v = model().encode(list(texts), batch_size=batch_size, normalize_embeddings=True,
                       convert_to_numpy=True, show_progress_bar=show)
    return v.astype(np.float32)


def build_index(show=True):
    docs = documents()
    vecs = embed([d["text"] for d in docs], show=show)
    np.savez_compressed(INDEX, vecs=vecs.astype(np.float16), ids=np.array([d["id"] for d in docs]),
                        fp=np.array(_fingerprint(docs)))
    return len(docs)


_VEC = {}


def _load_local():
    docs = documents()
    if not INDEX.exists() or str(np.load(INDEX)["fp"]) != _fingerprint(docs):
        build_index(show=False)            # knowledge changed: rebuild once
    _VEC["local"] = np.load(INDEX)["vecs"].astype(np.float32)
    embed(["warm up"])


# ---------- our Hugging Face Space (see kisan_embed.py) ----------
def _load_space():
    """Loads the saved vectors. The app never builds them in this mode."""
    z = np.load(INDEX)
    if str(z["fp"]) != _fingerprint(documents()):
        raise RuntimeError("knowledge/index.npz is out of date: run python build_index.py")
    _VEC["space"] = z["vecs"].astype(np.float32)
    STATE["embed_model"] = MODEL_NAME


# ---------- keyword search (BM25) ----------
_TOK = re.compile(r"[a-z0-9]+|[ऀ-ॿ]+")
STOP = set("the a an of for to in on and or is are was what how which my i me can do does with about asked asking "
           "farmer kcc answer crop query information".split())


def _tokens(text):
    return [w for w in _TOK.findall(text.lower()) if w not in STOP and len(w) > 1]


@lru_cache(maxsize=1)
def _bm25():
    docs = documents()
    toks = [_tokens(d["title"] + " " + d["text"]) for d in docs]
    df = {}
    for ts in toks:
        for w in set(ts):
            df[w] = df.get(w, 0) + 1
    n = len(docs)
    idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}
    tf = [{} for _ in toks]
    for i, ts in enumerate(toks):
        for w in ts:
            tf[i][w] = tf[i].get(w, 0) + 1
    lens = np.array([len(ts) for ts in toks], dtype=np.float32)
    return tf, idf, lens, float(lens.mean())


def _keyword_scores(queries):
    tf, idf, lens, avg = _bm25()
    words = []
    for q in queries:
        words += _tokens(q)
    words = list(dict.fromkeys(words))
    s = np.zeros(len(tf), dtype=np.float32)
    k1, b = 1.4, 0.75
    for i, d in enumerate(tf):
        sc = 0.0
        for w in words:
            f = d.get(w)
            if f:
                sc += idf.get(w, 0) * f * (k1 + 1) / (f + k1 * (1 - b + b * lens[i] / avg))
        s[i] = sc
    # turn into a 0-1 scale (smooth, so strong matches still differ from each other)
    return s / (s + 8.0)


# ---------- choose and load ----------
def warm_up(space=None, prefer=None, token=None):
    """Picks the search method and loads it (slow parts run in the app's background thread)."""
    _SPACE.update(name=space, token=token)
    _bm25()
    STATE["memory_mb"] = memory_limit_mb()
    prefer = (prefer or "auto").lower()
    try:
        if prefer == "local":          # only when asked: the model needs several hundred MB
            STATE["status"] = "loading local multilingual model"
            _load_local()
            STATE["backend"], STATE["status"] = "local", "ready"
            return
        if space and prefer in ("auto", "space") and INDEX.exists():
            _load_space()
            STATE["backend"], STATE["status"] = "space", "ready"
            try:                       # wake the Space now, before the first farmer asks
                kisan_embed.embed(["warm up"], space, token, timeout=60)
            except Exception as e:
                STATE["error"] = f"{type(e).__name__}: {str(e)[:300]}"
            return
        STATE["status"] = "ready (keyword search)"
    except Exception as e:
        STATE["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        STATE["backend"], STATE["status"] = "keyword", "ready (keyword search after an error)"


MIN_SCORE = {"local": 0.45, "space": 0.45, "keyword": 0.18}


def search(question, k=6, crop_hint=None, extra_queries=(), context_queries=()):
    """Top-k documents for the question, best first, each with a 0-1 'score' and 'relevant'.
    crop_hint: a disease class to prefer (ONLY when the farmer asked about the checked leaf).
    extra_queries: e.g. an English translation of a Hindi/Marathi question (better matches).
    context_queries: the question with crop / problem filled in from earlier messages. It counts for less in
    the ranking, so the new question's own words decide which documents come first."""
    docs = documents()
    g = gloss(question)
    extra_queries = [q for q in (*extra_queries, g) if q]
    context = [q for q in context_queries if q]
    every = [question, *extra_queries, *context]
    n = len(every) - len(context)            # the first n are the new question's own words
    backend = STATE["backend"]
    try:
        if backend in ("local", "space"):
            qs = embed(every) if backend == "local" else kisan_embed.embed(every, _SPACE["name"], _SPACE["token"], timeout=8)
            sims = _VEC[backend] @ qs.T
            own_s, past_s = sims[:, :n].max(axis=1), sims[:, n:].max(axis=1) if context else None
        else:
            own_s, past_s = _keyword_scores(every[:n]), _keyword_scores(context) if context else None
        STATE["last_search"] = backend
    except Exception as e:                   # e.g. Space asleep: keyword search for this question
        STATE["last_search"] = f"keyword (because {backend} failed: {str(e)[:80]})"
        STATE["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        backend = "keyword"
        own_s, past_s = _keyword_scores(every[:n]), _keyword_scores(context) if context else None
    scores = own_s.astype(np.float32)        # decides the order
    best = scores                            # decides what is relevant at all
    if past_s is not None:
        best = np.maximum(scores, past_s.astype(np.float32))
        scores = 0.65 * scores + 0.35 * past_s.astype(np.float32)
    boost = np.zeros(len(docs), dtype=np.float32)
    crop = crop_of(" ".join(every))
    if crop:                                 # the question names a crop: prefer documents about it,
        boost += np.array([0.12 if d.get("crop") == crop else (-0.08 if d.get("crop") else 0.0)
                                    for d in docs], dtype=np.float32)   # and push other crops down
    if crop_hint:
        boost += np.array([0.25 if d.get("cls") == crop_hint else 0.0 for d in docs], dtype=np.float32)
    scores, best = scores + boost, best + boost
    order = np.argsort(-scores)
    kcc = [i for i in order[: k * 20] if docs[i]["kind"] == "kcc"][: k - 2]
    own = [i for i in order if docs[i]["kind"] != "kcc"][: k - len(kcc)]   # always keep our own guides in
    out = sorted((dict(docs[i], score=float(scores[i]), best=float(best[i])) for i in kcc + own), key=lambda d: -d["score"])
    for d in out:
        d["relevant"] = d["best"] >= MIN_SCORE[backend]
        d["backend"] = backend
    return out


@lru_cache(maxsize=1)
def documents_by_id():
    return {d["id"]: d for d in documents()}


def local_advice(cls, lang):
    """Short treatment advice for a disease class in the farmer's language (from translations.json)."""
    return _tr()[lang]["treatments"].get(cls) or _tr()["en"]["treatments"].get(cls, "")
