"""Kisan Mitra answers: find the facts (kisan_kb.search), then let Gemini write a short,
simple answer from ONLY those facts, in the farmer's language. Then safety checks.

Gemini key: Streamlit secrets GEMINI_API_KEY (file .streamlit/secrets.toml, never committed).
Without a key the assistant still works: it shows the closest facts it found.
"""
import json
import re
from pathlib import Path

import kisan_kb
from i18n import t

HERE = Path(__file__).parent
KCC_NO = "1800-180-1551"
MODELS = ("gemini-2.5-flash", "gemini-flash-latest", "gemini-2.0-flash")
LAST = {"reason": None, "detail": None, "model": None}   # last Gemini problem (shown with ?debug=1)
LANG_NAME = {"en": "English", "hi": "Hindi (Devanagari script)", "mr": "Marathi (Devanagari script)"}

_banned = json.loads((HERE / "knowledge" / "banned_pesticides.json").read_text(encoding="utf-8"))
BANNED_WORDS = [w.lower() for w in _banned["match_words"]]
BANNED_NAMES = ", ".join(_banned["names"])

SPRAY_WORDS = ["spray", "pesticide", "insecticide", "fungicide", "herbicide", "bactericide", "miticide", "acaricide",
               "weedicide", "chemical", "फवारणी", "फवारा", "कीटकनाशक", "बुरशीनाशक", "तणनाशक", "छिड़काव", "छिडकाव",
               "कीटनाशक", "फफूंदनाशक", "खरपतवारनाशी", "दवा", "औषध", "रसायन", "रासायनिक"]
# a spray dose such as "30 ml", "2.5 g/litre", "40 ग्राम", "20 मिली" -> replaced by "dose as on the label"
DOSE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:ml|mili|मिली|मि\.ली\.?|मिलि|g|gm|gms|gram|grams|ग्राम|ग्रॅम|cc)(?![a-z])"
                  r"(?:\s*(?:/|per|प्रति|प्रती|in)?\s*(?:\d+\s*)?(?:l|lit|lits|litre|liter|liters|litres|लीटर|लिटर|pump|पंप)(?![a-z])"
                  r"(?:\s*of\s*water)?\.?)?", re.I)

MARATHI_HINTS = ("आहे", "काय", "कसे", "कशी", "मध्ये", "साठी", "करावे", "करावी", "आणि", "नाही", "पाने", "झाड", "शेत", "माझ्या", "येतात", "द्यावे",
                 "वरील", "ांवर", "ावर", "च्या", "ची ", "चे ", "केव्हा", "कोणते", "उपाय", "सेंद्रिय", "तपासणी", "फवारणी", "खत")
HINDI_HINTS = ("है", "क्या", "कैसे", "में", "के लिए", "करें", "और", "नहीं", "पत्ते", "पत्तियों", "खेत", "मेरे", "हैं", "दें")


def detect_lang(text, ui_lang="en"):
    """Language of the question: Devanagari -> Hindi or Marathi (by common words), else English."""
    if not re.search(r"[ऀ-ॿ]", text):
        return "en"
    mr = sum(w in text for w in MARATHI_HINTS)
    hi = sum(w in text for w in HINDI_HINTS)
    if mr == hi:
        return ui_lang if ui_lang in ("hi", "mr") else "hi"
    return "mr" if mr > hi else "hi"


# ---------------- Gemini ----------------
def _client(key):
    from google import genai
    return genai.Client(api_key=key)


class AIError(Exception):
    """reason: key_invalid | quota | model | network | package | empty | other"""
    def __init__(self, reason, detail=""):
        super().__init__(f"{reason}: {detail}")
        self.reason, self.detail = reason, str(detail)[:400]


def why(e):
    """Turn a Gemini error into a simple reason the owner can act on."""
    if isinstance(e, AIError):
        return e.reason
    if isinstance(e, ImportError):
        return "package"
    m = f"{type(e).__name__} {e}".upper()
    if any(w in m for w in ("API_KEY_INVALID", "API KEY NOT VALID", "API KEY EXPIRED", "PERMISSION_DENIED",
                             "UNAUTHENTICATED", "401", "403")):
        return "key_invalid"
    if "429" in m or "RESOURCE_EXHAUSTED" in m or "QUOTA" in m:
        return "quota"
    if "404" in m or "NOT_FOUND" in m:
        return "model"
    if any(w in m for w in ("CONNECT", "TIMEOUT", "TIMED OUT", "NETWORK", "SSL", "503", "UNAVAILABLE", "GETADDRINFO")):
        return "network"
    return "other"


def _generate(key, model_pref, system, prompt, temperature=0.2, max_tokens=2048):
    try:
        from google.genai import types
    except ImportError as e:
        raise AIError("package", e)
    client = _client(key)
    last = None
    for m in dict.fromkeys([model_pref, *MODELS]):
        if not m:
            continue
        # gemini-2.5 "thinks" first and those hidden tokens use up max_output_tokens -> empty answer.
        # So thinking is switched off; if a model does not know that setting, try once without it.
        for think_off in (True, False):
            try:
                extra = {"thinking_config": types.ThinkingConfig(thinking_budget=0)} if think_off else {}
                r = client.models.generate_content(
                    model=m, contents=prompt,
                    config=types.GenerateContentConfig(system_instruction=system, temperature=temperature,
                                                       max_output_tokens=max_tokens, **extra))
                if r.text and r.text.strip():
                    LAST.update(reason=None, detail=None, model=m)
                    return r.text.strip()
                fin = getattr(r.candidates[0], "finish_reason", "?") if r.candidates else "no candidates"
                last = AIError("empty", f"{m}: empty answer ({fin})")
                break
            except Exception as e:            # model name not available, quota, network...
                last = e
                if why(e) == "key_invalid":   # a wrong key will not work with any model
                    raise AIError("key_invalid", e)
                if why(e) != "other":          # retry without the thinking setting only for odd errors
                    break
    raise AIError(why(last), last)


def _to_english(key, model, question):
    """Short English version of a Hindi/Marathi question, used only to search better."""
    try:
        return _generate(key, model, "Translate the farmer's question to simple English. Reply with the translation only.",
                         question, temperature=0, max_tokens=120)
    except AIError as e:
        LAST.update(reason=e.reason, detail=e.detail)
        if e.reason == "key_invalid":
            raise
        return None


SYSTEM = """You are Kisan Mitra, a friendly farming assistant for small farmers in Maharashtra, India.
Rules:
1. Answer ONLY with facts from the numbered CONTEXT. Do not use outside knowledge. If the CONTEXT does not
   answer the question, say clearly that you do not have this information and suggest calling the
   Kisan Call Centre at 1800-180-1551 (free). Do not guess.
2. Write in {lang_name}, the same language as the question. Use very simple, everyday words a farmer
   uses; short sentences; at most 6 short points or 120 words. Use digits 0-9.
3. Pesticides, fungicides, insecticides, herbicides or any medicine/spray: name only the product TYPE or
   active-ingredient group (for example "copper-based fungicide", "mancozeb-type fungicide", "neem oil").
   NEVER give a dose, quantity or mixing amount; say "follow the dose on the label". Do not name brands.
   Prefer organic / safe options first.
4. NEVER recommend any pesticide banned or restricted in India, even if the CONTEXT mentions it:
   {banned}.
5. After each fact, cite the context number in square brackets, like [2].
"""


def _context_block(docs):
    return "\n".join(f"[{i}] {d['title']}\n{d['text'][:1200]}" for i, d in enumerate(docs, 1))


# ---------------- safety ----------------
def mentions_banned(text):
    low = text.lower()
    return any(w in low for w in BANNED_WORDS)


def is_spray_topic(*texts):
    low = " ".join(texts).lower()
    return any(w in low for w in SPRAY_WORDS)


def make_safe(answer, question, lang):
    """Remove spray doses, block banned pesticides, add the 'ask your officer' line for sprays."""
    if mentions_banned(answer):
        return t("kb_banned", lang, kcc=KCC_NO), True
    answer = DOSE.sub(t("kb_label_dose", lang), answer)
    if is_spray_topic(answer, question) and t("kb_spray_warn", lang) not in answer:
        answer = answer.rstrip() + "\n\n⚠️ " + t("kb_spray_warn", lang)
    return answer, False


# ---------------- main entry ----------------
def answer(question, ui_lang="en", key=None, model=None, disease_cls=None, history=()):
    """Returns dict: text, lang, sources (list of {n, title, kind}), mode ('ai' | 'facts' | 'none'),
    ai_reason (why AI writing was off, or None) and matches (top search results, for ?debug=1).
    disease_cls: ONLY when the farmer asked about the leaf they just checked ("Ask about this disease")."""
    question = " ".join(str(question).split())[:500]
    lang = detect_lang(question, ui_lang)
    if mentions_banned(question):          # asking about a banned pesticide: say so straight away
        return {"text": t("kb_banned", lang, kcc=KCC_NO), "lang": lang, "sources": [], "mode": "none"}
    extra = []
    reason = None if key else "key_missing"
    if key and lang != "en":
        try:
            en = _to_english(key, model, question)
        except AIError as e:
            en, reason = None, e.reason
        if en:
            extra.append(en)
    if disease_cls:      # "Ask about this disease": search with the disease name too
        extra.append(kisan_kb.documents_by_id().get(f"disease:{disease_cls}", {}).get("title", ""))
    docs = kisan_kb.search(question, k=6, crop_hint=disease_cls, extra_queries=[q for q in extra if q])
    matches = [{"title": d["title"], "score": round(d["score"], 3), "kind": d["kind"], "backend": d["backend"]}
               for d in docs[:5]]
    good = [d for d in docs if d["relevant"]]
    if disease_cls:
        own = kisan_kb.documents_by_id().get(f"disease:{disease_cls}")
        if own and own["id"] not in {d["id"] for d in good}:
            good.insert(0, dict(own, score=1.0))
    if not good:
        return {"text": t("kb_not_found", lang, kcc=KCC_NO), "lang": lang, "sources": [], "mode": "none",
                "ai_reason": reason, "matches": matches}

    if key and reason != "key_invalid":
        past = "\n".join(f"{'Farmer' if r == 'user' else 'Kisan Mitra'}: {m[:300]}" for r, m in list(history)[-4:])
        disease_note = (f"The farmer just photographed a leaf and the app found: {kisan_kb.documents_by_id()[f'disease:{disease_cls}']['title']}.\n"
                        if disease_cls and f"disease:{disease_cls}" in kisan_kb.documents_by_id() else "")
        prompt = (f"CONTEXT:\n{_context_block(good)}\n\n{disease_note}"
                  + (f"Earlier conversation:\n{past}\n\n" if past else "")
                  + f"Farmer's question ({LANG_NAME[lang]}): {question}")
        try:
            text = _generate(key, model, SYSTEM.format(lang_name=LANG_NAME[lang], banned=BANNED_NAMES), prompt)
            text = re.sub(r"\s*\[(\d+(?:\s*,\s*\d+)*)\]", lambda m: " " + "".join(f"[{x.strip()}]" for x in m.group(1).split(",")), text)
            cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if 0 < int(n) <= len(good)})
            text, blocked = make_safe(text, question, lang)
            used = cited or list(range(1, len(good) + 1))
            sources = [] if blocked else [{"n": n, "title": good[n - 1]["title"], "kind": good[n - 1]["kind"]} for n in used]
            return {"text": text, "lang": lang, "sources": sources, "mode": "ai", "ai_reason": None, "matches": matches}
        except Exception as e:   # wrong key / quota / no internet: fall back to showing the facts
            reason = why(e)
            LAST.update(reason=reason, detail=getattr(e, "detail", None) or str(e)[:400])

    # No AI available: show the closest facts we found (our own disease / crop notes first)
    top = good[0]["score"]                  # our own notes first, but only if they match about as well
    best = sorted(good, key=lambda d: (d["kind"] == "kcc" or d["score"] < top - 0.06, -d["score"]))[:2]
    parts = []
    for d in best:
        if d["kind"] == "disease":
            parts.append(f"**{d['title']}** — {t('kb_short_advice', lang)}: " + kisan_kb.local_advice(d["cls"], lang))
        else:
            parts.append(f"**{d['title']}** — {d['text'][:420]}")
    text, blocked = make_safe("\n\n".join(parts), question, lang)
    why_text = t("ai_why_" + (reason or "other"), lang)
    text = "_" + why_text + "_\n\n" + t("kb_no_ai", lang) + "\n\n" + text
    sources = [] if blocked else [{"n": i, "title": d["title"], "kind": d["kind"]} for i, d in enumerate(best, 1)]
    return {"text": text, "lang": lang, "sources": sources, "mode": "facts", "ai_reason": reason, "matches": matches}
