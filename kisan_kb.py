"""Kisan Mitra knowledge base + semantic search.

Every fact in knowledge/ becomes a short "document". Each document is turned into numbers
(an embedding) by the multilingual model paraphrase-multilingual-MiniLM-L12-v2, so a question
in English, Hindi or Marathi finds documents with the same meaning, whatever their language.

The embeddings are saved once in knowledge/index.npz (python build_index.py) and only
loaded when the app starts. If the knowledge files change, the index is rebuilt automatically.
"""
import hashlib
import json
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
    "औषध": "medicine pesticide", "पीला": "yellow", "पीली": "yellow", "पिवळ": "yellow", "लाल": "red", "सूख": "drying", "वाळ": "drying wilting",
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


def _fingerprint(docs):
    h = hashlib.sha1(MODEL_NAME.encode())
    for d in docs:
        h.update(d["id"].encode()); h.update(d["text"].encode("utf-8"))
    return h.hexdigest()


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


@lru_cache(maxsize=1)
def _index():
    docs = documents()
    if not INDEX.exists() or str(np.load(INDEX)["fp"]) != _fingerprint(docs):
        build_index(show=False)            # knowledge changed: rebuild once
    z = np.load(INDEX)
    return z["vecs"].astype(np.float32), docs


def warm_up():
    """Load the model and index (slow the first time); call in a background thread."""
    _index(); embed(["warm up"])


def search(question, k=6, crop_hint=None, extra_queries=()):
    """Top-k documents for the question, best first, each with a 0-1 'score'.
    extra_queries: e.g. an English translation of a Hindi/Marathi question (better matches)."""
    vecs, docs = _index()
    g = gloss(question)
    extra_queries = [q for q in (*extra_queries, g) if q]
    qs = embed([question, *extra_queries])
    scores = (vecs @ qs.T).max(axis=1)
    crop = crop_of(" ".join([question, *extra_queries]))
    if crop:                                 # the question names a crop: prefer documents about it
        scores = scores + np.array([0.12 if d.get("crop") == crop else 0.0 for d in docs], dtype=np.float32)
    if crop_hint:                            # the farmer just checked this disease: lift its document
        for i, d in enumerate(docs):
            if d.get("cls") == crop_hint:
                scores[i] += 0.25
    top = np.argsort(-scores)[: k * 12]
    out, seen_kcc = [], 0
    for i in top:
        d = dict(docs[i], score=float(scores[i]))
        if d["kind"] == "kcc":
            if seen_kcc >= k - 2:              # keep room for our own disease / guide documents
                continue
            seen_kcc += 1
        out.append(d)
        if len(out) == k:
            break
    if len(out) < k:                           # not enough of our own documents: fill up with KCC answers
        have = {d["id"] for d in out}
        out += [dict(docs[i], score=float(scores[i])) for i in top if docs[i]["id"] not in have][: k - len(out)]
        out.sort(key=lambda d: -d["score"])
    return out


@lru_cache(maxsize=1)
def documents_by_id():
    return {d["id"]: d for d in documents()}


def local_advice(cls, lang):
    """Short treatment advice for a disease class in the farmer's language (from translations.json)."""
    return _tr()[lang]["treatments"].get(cls) or _tr()["en"]["treatments"].get(cls, "")
