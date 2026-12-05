"""Kisan Mitra answers: find the facts (kisan_kb.search), then let Gemini write a short,
simple answer from ONLY those facts, in the farmer's language. Then safety checks.

Main AI: Groq (secret GROQ_API_KEY, model GROQ_MODEL). Backup: Gemini (GEMINI_API_KEY, GEMINI_MODEL).
Keys live in .streamlit/secrets.toml, never committed.
Without a key the assistant still works: it shows the closest facts it found.
"""
import json
import re
import time
from pathlib import Path

import requests

import kisan_kb
import kisan_web
from i18n import t

HERE = Path(__file__).parent
KCC_NO = "1800-180-1551"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_DEFAULT = "qwen/qwen3.8-27b"      # change with the secret GROQ_MODEL
TIMEOUT = 15                           # seconds, for each AI request
DEFAULT_MODEL = "gemini-3.8-flash"   # change with the secret GEMINI_MODEL
FALLBACKS = ("gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash")   # only if listing models fails
MAX_TRIES = 2                          # Gemini is only the backup: do not keep the farmer waiting
_FLASH = re.compile(r"gemini-(\d+(?:\.\d+)?)-flash(-lite)?")   # plain text models only (no image / preview)
_listed = {}                          # key -> flash models that key can use
_failed = {}                          # model -> when it last failed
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
    from google.genai import types
    # give up on a stuck model after TIMEOUT seconds and move to the next one (no hidden retries)
    return genai.Client(api_key=key, http_options=types.HttpOptions(
        timeout=TIMEOUT * 1000, retry_options=types.HttpRetryOptions(attempts=1)))


def flash_models(client, key):
    """Flash models this key can use for generateContent: newest first, then the "lite" ones."""
    if key not in _listed:
        try:
            found = []
            for m in client.models.list():
                name = m.name.split("/")[-1]
                hit = _FLASH.fullmatch(name)
                if hit and "generateContent" in (m.supported_actions or []):
                    found.append((hit.group(2) is None, float(hit.group(1)), name))
            _listed[key] = [name for _, _, name in sorted(found, reverse=True)]
        except Exception:
            return list(FALLBACKS)
    return _listed[key]


def models_to_try(client, key, preferred):
    """The chosen model, then the newest "lite" one (usually free when the big ones are busy), then the
    other flash models. A model that failed in the last 5 minutes goes to the back of the line."""
    first = preferred or DEFAULT_MODEL
    others = flash_models(client, key)
    lite = [n for n in others if n.endswith("-lite")][:1]
    names = list(dict.fromkeys([first, *lite, *others]))
    now = time.time()
    names.sort(key=lambda n: now - _failed.get(n, 0) < 300)      # stable: keeps the order otherwise
    return names[:MAX_TRIES]


class AIError(Exception):
    """reason: key_invalid | quota | model | busy | network | package | empty | other"""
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
    if "503" in m or "UNAVAILABLE" in m or "OVERLOADED" in m:
        return "busy"
    if any(w in m for w in ("CONNECT", "TIMEOUT", "TIMED OUT", "NETWORK", "SSL", "GETADDRINFO")):
        return "network"
    return "other"


def _generate(key, model_pref, system, prompt, temperature=0.2, max_tokens=2048):
    try:
        from google.genai import types
    except ImportError as e:
        raise AIError("package", e)
    client = _client(key)
    last = None
    for m in models_to_try(client, key, model_pref):
        # newer models "think" first and those hidden tokens use up max_output_tokens -> empty answer.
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
                if why(e) != "other" or not think_off:   # retry without the thinking setting only for odd errors
                    _failed[m] = time.time()
                    break
    raise AIError(why(last), last)


def _groq(key, model_pref, system, prompt, temperature=0.2, max_tokens=1024):
    """One answer from Groq (OpenAI-compatible API)."""
    model = model_pref or GROQ_DEFAULT
    body = {"model": model, "temperature": temperature, "max_completion_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    if model.startswith("qwen/"):
        body["reasoning_effort"] = "none"            # answer straight away, no hidden "thinking"
    try:
        r = requests.post(GROQ_URL, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise AIError("network", f"Groq: {type(e).__name__}")
    if r.status_code != 200:
        reason = {401: "key_invalid", 403: "key_invalid", 404: "model", 429: "quota"}.get(
            r.status_code, "busy" if r.status_code >= 500 else "other")
        raise AIError(reason, f"Groq {r.status_code}: {r.text}")
    try:
        text = r.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise AIError("other", f"Groq: unexpected reply {e!r}")
    text = re.sub(r"<think>.*?(</think>|$)", "", text, flags=re.S).strip()
    if not text:
        raise AIError("empty", f"Groq {model}: empty answer")
    LAST.update(reason=None, detail=None, model=model)
    return text


def _write(ai, system, prompt, **kw):
    """Groq first, then Gemini. ai = dict(groq_key, groq_model, key, model)."""
    error = AIError("key_missing")
    if ai["groq_key"]:
        try:
            return _groq(ai["groq_key"], ai["groq_model"], system, prompt, **kw)
        except AIError as e:
            error = e
            LAST.update(reason=e.reason, detail=e.detail)
    if ai["key"]:
        try:
            return _generate(ai["key"], ai["model"], system, prompt, **kw)
        except Exception as e:
            error = AIError(why(e), getattr(e, "detail", None) or e)
            LAST.update(reason=error.reason, detail=error.detail)
    raise error


SYSTEM = """You are Kisan Mitra, a friendly farming assistant for small farmers in Maharashtra, India.
Rules:
1. Take farming facts ONLY from the numbered CONTEXT. Do not use outside knowledge and do not guess.
   Use the earlier conversation to understand what the farmer means ("it", "my crop", a crop named before).
   - If the question is vague (crop or symptom unclear), never refuse. First give the general advice the
     CONTEXT does support (if any; but do not tell the farmer to spray anything until the cause is clear), then ask exactly ONE short follow-up question with 2 or 3 options in
     plain words, for example "Which do you see on the apple leaves: dark scaly spots (scab), brown rings
     or rotting fruit (black rot), or orange spots (cedar rust)?" Take the options from the CONTEXT or from
     KNOWN DISEASES. If the crop is unknown, ask which crop. When the symptom is still unclear (e.g. only
     "yellow leaves"), your answer MUST end with that question about what exactly they see (where on the
     plant, spots or whole leaf, insects) and must NOT mention the Call Centre.
   - If the question is clear but the CONTEXT does not answer it (for example it only has a shop or phone contact), reply with exactly: NEED_WEB
   - Suggest the Kisan Call Centre (1800-180-1551, free) only when you really cannot help.
2. Write ONLY in {lang_name} (the language the farmer chose), even if the question, the earlier conversation or
   the CONTEXT is in another language. Use very simple, everyday words a farmer
   uses; short sentences; at most 6 short points or 120 words. Use digits 0-9.
3. Pesticides, fungicides, insecticides, herbicides or any medicine/spray: name only the product TYPE or
   active-ingredient group (for example "copper-based fungicide", "mancozeb-type fungicide", "neem oil").
   NEVER give a dose, quantity or mixing amount; say "follow the dose on the label". Do not name brands.
   Prefer organic / safe options first. Never write a brand name (such as Confidor or Bavistin), even if the
   CONTEXT has one. Use only CONTEXT entries about the same crop and the same problem as the question.
4. NEVER recommend any pesticide banned or restricted in India, even if the CONTEXT mentions it:
   {banned}.
5. After each fact, cite the context number in square brackets, like [2].
6. Do not repeat advice already given in the earlier conversation. Answer only the new question, directly,
   with the new details. If the CONTEXT has nothing new, say so in one line.
7. Whenever you ask a follow-up question, add one LAST line exactly in this form (keep the word OPTIONS in
   English, write the choices in {lang_name}, 2 to 4 short choices of 1-5 words):
   OPTIONS: first choice | second choice | third choice
"""


def _context_block(docs):
    return "\n".join(f"[{i}] {d['title']}\n{d['text'][:1200]}" for i, d in enumerate(docs, 1))


def transcribe(key, model_pref, audio, lang, mime="audio/wav"):
    """The words in a recorded or uploaded question (audio bytes), using Gemini. None if it could not be done."""
    if not key or not audio:
        return None
    try:
        from google.genai import types
        client = _client(key)
        for m in models_to_try(client, key, model_pref):
            try:
                r = client.models.generate_content(model=m, contents=[
                    types.Part.from_bytes(data=audio, mime_type=mime),
                    f"Write down exactly what is said, in {LANG_NAME[lang]}. Reply with the words only. "
                    "If there is no speech, reply with nothing."])
                return (r.text or "").strip()[:500] or None
            except Exception as e:
                _failed[m] = time.time()
                LAST.update(reason=why(e), detail=str(e)[:400])
    except Exception as e:
        LAST.update(reason=why(e), detail=str(e)[:400])
    return None


# ---------------- conversation memory ----------------
REWRITE = """You read a farmer's chat. Reply with ONLY this JSON:
{"query": "<the farmer's latest need as one complete English search question, filling in the crop and problem
from earlier messages>", "latest": "<only the latest message in English, nothing added from earlier messages>",
"crop": "<crop in English, or empty>", "vague": <true if the crop or the symptom is
still too unclear to give one specific answer, else false>}
Farm words: करपा / झुलसा = blight, भुरी = powdery mildew, तांबेरा / रतुआ = rust, मावा = aphids."""


def _understand(ai, question, past):
    try:
        raw = _write(ai, REWRITE, f"Earlier conversation:\n{past or '-'}\n\nFarmer's latest message: {question}",
                     temperature=0, max_tokens=1024)
        d = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
        return str(d.get("query") or "")[:300], str(d.get("latest") or "")[:300], str(d.get("crop") or "").lower(), bool(d.get("vague"))
    except (AIError, AttributeError, ValueError):
        return "", "", "", False


def _crop_diseases(crop):
    """Our disease notes for one crop (not the "healthy" entries)."""
    key = kisan_kb.crop_of(crop) if crop else None
    if not key:
        return []
    return [d for d in kisan_kb.documents() if d["kind"] == "disease" and d.get("crop") == key
            and "healthy" not in d["cls"].lower()]


# ---------------- web search ----------------
WEB_SYSTEM = """You are Kisan Mitra, helping small farmers in India. Search the web and prefer these trusted sources:
{sites}, Krishi Vigyan Kendra (KVK) and agricultural university sites. Do not use shopping sites, forums or blogs.
Write in {lang_name}, very simple words, short points, at most 120 words. Give no brand names and no pesticide
dose or mixing amount; say "follow the dose on the label" and "ask your KVK". Never recommend a pesticide banned
in India: {banned}."""


def _from_web(query, question, lang, ai, tavily_key):
    """Answer from trusted web pages, or None."""
    system = WEB_SYSTEM.format(sites=", ".join(kisan_web.SITES), lang_name=LANG_NAME[lang], banned=BANNED_NAMES)
    prompt = f"Farmer's question (India): {query}\nAnswer in {LANG_NAME[lang]}."
    text, sources = "", []
    if ai["key"]:
        try:
            client = _client(ai["key"])
            model = models_to_try(client, ai["key"], ai["model"])[0]
            text, sources = kisan_web.gemini_search(client, model, prompt, system)
        except Exception as e:
            LAST.update(reason=why(e), detail=f"web search: {str(e)[:300]}")
    if not (text and sources) and tavily_key:
        try:
            sources = kisan_web.tavily_search(tavily_key, query)
            if sources:
                pages = "\n\n".join(f"{s['title']} ({s['site']}): {s['text']}" for s in sources)
                text = _write(ai, system + "\nUse ONLY the web pages given.", f"{pages}\n\n{prompt}")
        except Exception as e:
            text = ""
            LAST.update(reason=why(e), detail=f"Tavily: {type(e).__name__}")
    if not (text and sources):
        return None
    text, blocked = make_safe(re.sub(r"\s*\[[\d, ]+\]", "", text), question, lang)
    return {"text": text, "lang": lang, "sources": [], "mode": "web", "ai_reason": None,
            "web": [] if blocked else [{k: s[k] for k in ("url", "site", "title")} for s in sources[:4]]}


# ---------------- safety ----------------
def mentions_banned(text):
    low = text.lower()
    return any(w in low for w in BANNED_WORDS)


def is_spray_topic(*texts):
    low = " ".join(texts).lower()
    return any(w in low for w in SPRAY_WORDS)


def split_options(text):
    """Take the "OPTIONS: a | b | c" line out of an answer -> (text, [choices shown as buttons])."""
    found = re.findall(r"^[ 	*_>-]*OPTIONS[ 	*_]*[:：](.+)$", text, re.M)
    text = re.sub(r"^[ 	*_>-]*OPTIONS[ 	*_]*[:：].*$", "", text, flags=re.M).strip()
    options = []
    for part in (found[-1].split("|") if found else []):
        part = re.sub(r"\[\d+\]", "", part).strip(" *_.;")
        if part and len(part) <= 60 and not mentions_banned(part) and part not in options:
            options.append(part)
    return text, options[:4] if len(options) > 1 else []


def make_safe(answer, question, lang):
    """Remove spray doses, block banned pesticides, add the 'ask your officer' line for sprays."""
    if mentions_banned(answer):
        return t("kb_banned", lang, kcc=KCC_NO), True
    answer = DOSE.sub(t("kb_label_dose", lang), answer)
    if is_spray_topic(answer, question) and t("kb_spray_warn", lang) not in answer:
        answer = answer.rstrip() + "\n\n⚠️ " + t("kb_spray_warn", lang)
    return answer, False


# ---------------- translate earlier messages (the farmer switched language) ----------------
TRANSLATE = """You translate messages of a farming chat in India into {lang_name}.
The input is JSON: {{"text": "...", "options": ["..."]}}. Reply with ONLY JSON of the same shape.
- Keep the meaning exactly. Do not add, remove, explain or answer anything: even a question is only translated.
- Use very simple, everyday words a farmer uses. Use digits 0-9.
- Keep citation marks such as [1] [2], emojis, links, phone numbers and markdown exactly.
- Translate every option; same number and same order.
- Never add a pesticide, brand name or dose that is not in the input.
- Name pests and diseases correctly (Hindi word / Marathi word = English; use the target language's word): माहू / मावा = aphids; सफेद मक्खी / पांढरी माशी =
  whitefly; सुंडी / अळी = caterpillar; गुलाबी सुंडी / गुलाबी बोंडअळी = pink bollworm; तेला / तुडतुडे = jassids;
  फुलकिडे = thrips; झुलसा / करपा = blight; चूर्णी फफूंद / भुरी = powdery mildew; रतुआ / तांबेरा = rust; उकठा / मर = wilt."""
_FIXED = ("kb_banned", "kb_not_found")      # whole messages we already have in every language


def _marks(text):
    return sorted(re.findall(r"\[\d+\]", text))


def translate(text, options, source, target, role="bot", key=None, model=None, groq_key=None, groq_model=None):
    """{"text", "options"} in the target language, or None (then the original is shown)."""
    options = list(options or [])
    # our own fixed sentences are not sent to the AI: we use our own wording in the new language
    for name in _FIXED:
        if not options and text == t(name, source, kcc=KCC_NO):
            return {"text": t(name, target, kcc=KCC_NO), "options": []}
    body, warn = text, ""
    own_warn = "\n\n⚠️ " + t("kb_spray_warn", source)
    if role == "bot" and body.endswith(own_warn):
        body, warn = body[:-len(own_warn)], "\n\n⚠️ " + t("kb_spray_warn", target)
    if not (groq_key or key):
        return None
    ai = {"groq_key": groq_key, "groq_model": groq_model, "key": key, "model": model}
    system = TRANSLATE.format(lang_name=LANG_NAME[target])
    asked = json.dumps({"text": body, "options": options}, ensure_ascii=False)
    for attempt in (1, 2):
        try:
            raw = _write(ai, system, asked, temperature=0 if attempt == 1 else 0.3, max_tokens=3000)
        except Exception as e:        # AI not available
            LAST.update(reason=why(e), detail=f"translate: {str(e)[:300]}")
            return None
        try:
            d = json.loads(re.search(r"\{.*\}", raw, re.S).group(0), strict=False)
            new, choices = d["text"].strip(), [str(o).strip() for o in d.get("options") or []]
            # safety: reject a translation that lost a citation or an option, or brought in a banned pesticide
            if (new and _marks(new) == _marks(body) and len(choices) == len(options) and all(choices)
                    and (mentions_banned(" ".join([text, *options])) or not mentions_banned(" ".join([new, *choices])))):
                if role == "bot":
                    new = DOSE.sub(t("kb_label_dose", target), new)
                return {"text": new + warn, "options": choices}
        except (AttributeError, KeyError, TypeError, ValueError):
            pass
        LAST.update(reason="other", detail=f"translate: reply {attempt} failed the checks")
        if ai["key"]:                 # second try with the backup AI, if there is one
            ai = dict(ai, groq_key=None)
    return None


# ---------------- main entry ----------------
def answer(question, ui_lang="en", key=None, model=None, disease_cls=None, history=(),
           groq_key=None, groq_model=None, tavily_key=None):
    """Returns dict: text, lang, sources (list of {n, title, kind}), mode ('ai' | 'facts' | 'none'),
    ai_reason (why AI writing was off, or None) and matches (top search results, for ?debug=1).
    disease_cls: ONLY when the farmer asked about the leaf they just checked ("Ask about this disease")."""
    question = " ".join(str(question).split())[:500]
    lang = ui_lang if ui_lang in LANG_NAME else "en"      # always answer in the language chosen at the top
    if mentions_banned(question):          # asking about a banned pesticide: say so straight away
        return {"text": t("kb_banned", lang, kcc=KCC_NO), "lang": lang, "sources": [], "mode": "none"}
    extra = []
    ai = {"groq_key": groq_key, "groq_model": groq_model, "key": key, "model": model}
    has_ai = bool(groq_key or key)
    reason = None if has_ai else "key_missing"
    # the last few messages give the meaning of "it", "what should I use", "it's cotton" ...
    past = "\n".join(f"{'Farmer' if r == 'user' else 'Kisan Mitra'}: {m[:400 if r == 'user' else 1500]}" for r, m in list(history)[-4:])
    query, latest, crop, vague = _understand(ai, question, past) if has_ai else ("", "", "", False)
    if latest:
        extra.append(latest)             # the new question itself, in English
    if disease_cls:      # "Ask about this disease": search with the disease name too
        extra.append(kisan_kb.documents_by_id().get(f"disease:{disease_cls}", {}).get("title", ""))
    docs = kisan_kb.search(question, k=6, crop_hint=disease_cls, extra_queries=[q for q in extra if q],
                           context_queries=[query] if query else [])
    matches = [{"title": d["title"], "score": round(d["score"], 3), "kind": d["kind"], "backend": d["backend"]}
               for d in docs[:5]]
    good = [d for d in docs if d["relevant"]]
    if disease_cls:
        own = kisan_kb.documents_by_id().get(f"disease:{disease_cls}")
        if own and own["id"] not in {d["id"] for d in good}:
            good.insert(0, dict(own, score=1.0))
    diseases = _crop_diseases(crop)
    if vague and diseases:        # "fungus on apple": give the AI all our apple diseases to ask about
        fungal = [d for d in diseases if d["id"] not in {g["id"] for g in good}]
        good = [g for g in good if g["kind"] == "disease"][:3] + fungal[:6] + [g for g in good if g["kind"] != "disease"][:2]

    def web():
        return None if vague else _from_web(query or question, question, lang, ai, tavily_key)

    if not good:                  # nothing close in our notes: try the web, else ask a follow-up
        found = web()
        if found:
            return dict(found, matches=matches)
    if not good and not has_ai:
        return {"text": t("kb_not_found", lang, kcc=KCC_NO), "lang": lang, "sources": [], "mode": "none",
                "ai_reason": reason, "matches": matches}

    if has_ai:
        disease_note = (f"The farmer just photographed a leaf and the app found: {kisan_kb.documents_by_id()[f'disease:{disease_cls}']['title']}.\n"
                        if disease_cls and f"disease:{disease_cls}" in kisan_kb.documents_by_id() else "")
        known = ", ".join(d["title"] for d in diseases)
        prompt = (f"CONTEXT:\n{_context_block(good) or '(nothing found)'}\n\n{disease_note}"
                  + (f"KNOWN DISEASES of this crop: {known}\n\n" if known else "")
                  + (f"The farmer means: {query}\n" if query else "")
                  + (f"Earlier conversation:\n{past}\n\n" if past else "")
                  + f"Farmer's question: {question}\nWrite your whole answer and the OPTIONS in {LANG_NAME[lang]}.")
        try:
            system = SYSTEM.format(lang_name=LANG_NAME[lang], banned=BANNED_NAMES)
            text = _write(ai, system, prompt)
            if "NEED_WEB" in text:
                found = web() if good else None
                if found:
                    return dict(found, matches=matches)
                text = _write(ai, system, prompt + "\n\nNothing else was found. Do not reply NEED_WEB: say briefly "
                              "what you can, and ask ONE follow-up question with options.")
                text = text.replace("NEED_WEB", "").strip() or t("kb_not_found", lang, kcc=KCC_NO)
            text = re.sub(r"\s*\[(\d+(?:\s*,\s*\d+)*)\]", lambda m: " " + "".join(f"[{x.strip()}]" for x in m.group(1).split(",")), text)
            cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if 0 < int(n) <= len(good)})
            text, options = split_options(text)
            text, blocked = make_safe(text, question, lang)
            used = cited or list(range(1, len(good) + 1))
            sources = [] if blocked else [{"n": n, "title": good[n - 1]["title"], "kind": good[n - 1]["kind"]} for n in used]
            return {"text": text, "lang": lang, "sources": sources, "mode": "ai", "ai_reason": None, "matches": matches,
                    "options": [] if blocked else options}
        except Exception as e:   # wrong key / quota / no internet: fall back to showing the facts
            reason = why(e)
            LAST.update(reason=reason, detail=getattr(e, "detail", None) or str(e)[:400])

    # No AI available: show the closest facts we found (our own disease / crop notes first)
    if not good:
        return {"text": t("kb_not_found", lang, kcc=KCC_NO), "lang": lang, "sources": [], "mode": "none",
                "ai_reason": reason, "matches": matches}
    top = good[0]["score"]                  # our own notes first, but only if they match about as well
    best = sorted(good, key=lambda d: (d["kind"] == "kcc" or d["score"] < top - 0.06, -d["score"]))[:2]
    parts = []
    for d in best:
        if d["kind"] == "disease":
            parts.append(f"**{d['title']}** — {t('kb_short_advice', lang)}: " + kisan_kb.local_advice(d["cls"], lang))
        else:
            parts.append(f"**{d['title']}** — {d['text'][:420]}")
    text, blocked = make_safe("\n\n".join(parts), question, lang)
    note = t("ai_why_key_missing", lang) + " " + t("kb_no_ai", lang) if reason == "key_missing" else t("ai_busy", lang)
    text = "_" + note + "_\n\n" + text
    sources = [] if blocked else [{"n": i, "title": d["title"], "kind": d["kind"]} for i, d in enumerate(best, 1)]
    return {"text": text, "lang": lang, "sources": sources, "mode": "facts", "ai_reason": reason, "matches": matches}
