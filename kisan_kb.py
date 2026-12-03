"""Kisan Mitra knowledge base + semantic search.

Every fact in knowledge/ becomes a short "document". Each document is turned into numbers
(an embedding) by the multilingual model paraphrase-multilingual-MiniLM-L12-v2, so a question
in English, Hindi or Marathi finds documents with the same meaning, whatever their language.

The embeddings are saved once in knowledge/index.npz (python build_index.py) and only
loaded when the app starts. If the knowledge files change, the index is rebuilt automatically.

That model needs about 1 GB of memory on top of the leaf AI, which is too much for Streamlit
Cloud. So warm_up() picks: the local model on a big computer, Gemini embeddings on the cloud
(saved in knowledge/index_gemini.npz), and keyword search (BM25) meanwhile / without a key.
"""
import hashlib
import json
import math
import re
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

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
# Three ways to search (see warm_up). The app uses keyword search to stay small in memory:
#   "local"   : multilingual MiniLM on this computer (best, but needs ~1 GB extra memory)
#   "gemini"  : Gemini embeddings through the API (tiny memory; needs GEMINI_API_KEY)
#   "keyword" : simple keyword search (BM25) + farming glossary; always works, used meanwhile
# =====================================================================
GEMINI_EMBED_MODELS = ("text-embedding-004", "gemini-embedding-001")
GEMINI_INDEX = KB / "index_gemini.npz"
STATE = {"backend": "keyword", "status": "starting", "error": None, "progress": "", "memory_mb": None,
         "embed_model": None}
_KEY = {"key": None}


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


# ---------- Gemini embeddings ----------
def _gemini_embed(texts, task, key, model_name):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=key)
    out = []
    for i in range(0, len(texts), 100):                       # up to 100 texts per request
        batch = [t[:2000] for t in texts[i:i + 100]]
        for attempt in range(6):
            try:
                r = client.models.embed_content(model=model_name, contents=batch,
                                                config=types.EmbedContentConfig(task_type=task))
                out += [e.values for e in r.embeddings]
                break
            except Exception as e:
                msg = str(e)
                if ("429" in msg or "RESOURCE_EXHAUSTED" in msg) and attempt < 5:
                    time.sleep(15 * (attempt + 1))              # free tier: wait and try again
                    continue
                raise
        if len(texts) > 100:
            STATE["progress"] = f"{min(i + 100, len(texts))}/{len(texts)}"
    v = np.array(out, dtype=np.float32)
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def build_gemini_index(key):
    """Embeds every document with Gemini once and saves knowledge/index_gemini.npz (a few minutes)."""
    docs = documents()
    last = None
    for m in GEMINI_EMBED_MODELS:
        try:
            _gemini_embed(["test"], "RETRIEVAL_QUERY", key, m)
        except Exception as e:
            last = e
            continue
        vecs = _gemini_embed([d["text"] for d in docs], "RETRIEVAL_DOCUMENT", key, m)
        np.savez_compressed(GEMINI_INDEX, vecs=vecs.astype(np.float16), ids=np.array([d["id"] for d in docs]),
                            fp=np.array(_fingerprint(docs, m)), model=np.array(m))
        return m
    raise RuntimeError(f"Gemini embeddings not available: {last}")


def _load_gemini(key):
    docs = documents()
    ok = False
    if GEMINI_INDEX.exists():
        z = np.load(GEMINI_INDEX)
        ok = str(z["fp"]) == _fingerprint(docs, str(z["model"]))
    if not ok:
        STATE["status"] = "building Gemini index (keyword search meanwhile)"
        build_gemini_index(key)
    z = np.load(GEMINI_INDEX)
    _VEC["gemini"] = z["vecs"].astype(np.float32)
    STATE["embed_model"] = str(z["model"])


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
def warm_up(key=None, prefer=None):
    """Picks the search method and loads it (slow parts run in the app's background thread)."""
    _KEY["key"] = key
    _bm25()
    STATE["memory_mb"] = memory_limit_mb()
    prefer = (prefer or "auto").lower()
    try:
        if prefer == "local":          # only when asked: the model needs several hundred MB
            STATE["status"] = "loading local multilingual model"
            _load_local()
            STATE["backend"], STATE["status"] = "local", "ready"
            return
        # "auto" uses Gemini embeddings only if their index is already built (never builds it by itself)
        if key and (prefer == "gemini" or (prefer == "auto" and GEMINI_INDEX.exists())):
            _load_gemini(key)
            STATE["backend"], STATE["status"] = "gemini", "ready"
            return
        STATE["status"] = "ready (keyword search)"
    except Exception as e:
        STATE["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        STATE["backend"], STATE["status"] = "keyword", "ready (keyword search after an error)"


MIN_SCORE = {"local": 0.38, "gemini": 0.55, "keyword": 0.18}


def search(question, k=6, crop_hint=None, extra_queries=()):
    """Top-k documents for the question, best first, each with a 0-1 'score' and 'relevant'.
    crop_hint: a disease class to prefer (ONLY when the farmer asked about the checked leaf).
    extra_queries: e.g. an English translation of a Hindi/Marathi question (better matches)."""
    docs = documents()
    g = gloss(question)
    extra_queries = [q for q in (*extra_queries, g) if q]
    backend = STATE["backend"]
    try:
        if backend == "local":
            qs = embed([question, *extra_queries])
            scores = (_VEC["local"] @ qs.T).max(axis=1)
        elif backend == "gemini":
            qs = _gemini_embed([question, *extra_queries], "RETRIEVAL_QUERY", _KEY["key"], STATE["embed_model"])
            scores = (_VEC["gemini"] @ qs.T).max(axis=1)
        else:
            scores = _keyword_scores([question, *extra_queries])
    except Exception as e:                   # e.g. Gemini quota: keyword search for this question
        STATE["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        backend = "keyword"
        scores = _keyword_scores([question, *extra_queries])
    scores = scores.astype(np.float32)
    crop = crop_of(" ".join([question, *extra_queries]))
    if crop:                                 # the question names a crop: prefer documents about it,
        scores = scores + np.array([0.12 if d.get("crop") == crop else (-0.08 if d.get("crop") else 0.0)
                                    for d in docs], dtype=np.float32)   # and push other crops down
    if crop_hint:
        scores = scores + np.array([0.25 if d.get("cls") == crop_hint else 0.0 for d in docs], dtype=np.float32)
    order = np.argsort(-scores)
    kcc = [i for i in order[: k * 20] if docs[i]["kind"] == "kcc"][: k - 2]
    own = [i for i in order if docs[i]["kind"] != "kcc"][: k - len(kcc)]   # always keep our own guides in
    out = sorted((dict(docs[i], score=float(scores[i])) for i in kcc + own), key=lambda d: -d["score"])
    for d in out:
        d["relevant"] = d["score"] >= MIN_SCORE[backend]
        d["backend"] = backend
    return out


@lru_cache(maxsize=1)
def documents_by_id():
    return {d["id"]: d for d in documents()}


def local_advice(cls, lang):
    """Short treatment advice for a disease class in the farmer's language (from translations.json)."""
    return _tr()[lang]["treatments"].get(cls) or _tr()["en"]["treatments"].get(cls, "")
