import streamlit as st
import streamlit.components.v1 as components
import json
import base64
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import i18n
import tts
from i18n import t

st.set_page_config(page_title="Krushi Guard", page_icon="🌿", layout="wide")

HERE = Path(__file__).parent
LANGS = i18n.languages()                       # {"en": {...}, "hi": {...}, "mr": {...}}
PAGES = ("login", "home", "work", "ask")

# The 3D growing farm (farm_component/index.html). It is a small web page inside the app.
# Streamlit sends it the texts + chosen language; it sends back what the farmer clicked.
farm_scene = components.declare_component("farm_scene", path=str(HERE / "farm_component"))
# Small 🔊 button (speaker_component/index.html): browser voice if there is one, else an MP3 from the server.
speaker = components.declare_component("speaker", path=str(HERE / "speaker_component"))
# 🎤 button for Kisan Mitra (mic_component/index.html): speech -> text in the browser
mic = components.declare_component("mic", path=str(HERE / "mic_component"))

# ---------------- remember the farmer's choices for every page ----------------
ss = st.session_state
ss.setdefault("lang", "en")          # chosen language code
ss.setdefault("lang_chosen", False)  # has the farmer tapped a language yet?
ss.setdefault("page", "login")       # login -> home -> work (check crop)
ss.setdefault("name", "")
ss.setdefault("last_event", None)

# What the farm page told us last time (Streamlit keeps a component's value under its key)
ev = ss.get("farm")
if isinstance(ev, dict) and ev.get("n") != ss.last_event:
    ss.last_event = ev.get("n")
    if ev.get("lang") in LANGS:
        ss.lang = ev["lang"]
    ss.lang_chosen = bool(ev.get("chosen")) or ss.lang_chosen
    if ev.get("page") in PAGES:
        ss.page = ev["page"]
    ss.name = str(ev.get("name") or "")[:60]
    # 🔊 tapped on the login/home card and the browser has no voice for this language:
    # make the MP3 here (cached) and send it back to the farm to play.
    say_lang = ev.get("sayLang")
    if ev.get("say") in ("login", "home") and say_lang in LANGS:
        if ev["say"] == "login":
            words = f'{t("login_title", say_lang)}. {t("login_sub", say_lang)}'
        else:
            title = t("home_title_named", say_lang, name=ss.name) if ss.name else t("home_title", say_lang)
            words = f'{title}. {t("home_sub", say_lang)}'
        ss.farm_audio = {"n": ev["n"], "b64": tts.mp3_b64(words, say_lang)}

lang = ss.lang
DEV = lang in ("hi", "mr")   # Devanagari script


def get_base64_image(image_path):
    try:
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except FileNotFoundError:
        return ""


# First-load picture: the EMPTY farm (sky, hills, bare soil), painted by make_soil_still.py from the
# 3D scene's own camera and shapes, so the live farm fades in on top of it without a jump.
bg = get_base64_image("farm_soil.webp")          # wide screens
bg_tall = get_base64_image("farm_soil_tall.webp")  # phones (portrait)
css_text = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&family=Noto+Sans+Devanagari:wght@400;500;600;700;800&display=swap');
*, *::before, *::after {{ box-sizing: border-box; }}
.stApp, .stApp p, .stApp div, .stApp span:not([data-testid="stIconMaterial"]), .stApp label, .stApp button, .stApp summary {{
    font-family: {'"Noto Sans Devanagari", Poppins' if DEV else 'Poppins, "Noto Sans Devanagari"'}, system-ui, sans-serif;
}}
{'.stApp * { letter-spacing: 0 !important; }' if DEV else ''}
.stApp {{
    background: #e9d6b8 url("data:image/webp;base64,{bg}") center / cover no-repeat fixed;
}}
@media (max-aspect-ratio: 3/4) {{ .stApp {{ background-image: url("data:image/webp;base64,{bg_tall}"); }} }}
section[data-testid="stSidebar"], header[data-testid="stHeader"], [data-testid="stDecoration"] {{ display: none !important; }}

/* ---- the 3D farm fills the whole screen, behind everything ---- */
iframe[title*="farm_scene"] {{
    position: fixed !important; inset: 0 !important; width: 100vw !important;
    height: 100vh !important; height: 100dvh !important; border: 0; z-index: 0; display: block;
}}
[data-testid="stElementContainer"]:has(iframe[title*="farm_scene"]) {{ height: 0 !important; margin: 0 !important; opacity: 1 !important; }}
[data-testid="stElementContainer"]:has(iframe[title*="farm_scene"]) * {{ opacity: 1 !important; }}
.stApp [data-testid="stVerticalBlock"] > * {{ position: relative; z-index: 1; }}
.stApp [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:has(iframe[title*="farm_scene"]) {{ z-index: 0; position: static; }}
[data-testid="stMainBlockContainer"] {{ max-width: 1120px; padding-top: 0 !important; }}

/* the farm's top bar (logo, language switch, page tabs) stays clickable: page content scrolls below it */
[data-testid="stMain"] {{ margin-top: 74px !important; height: calc(100% - 74px) !important; }}
/* Hindi / Marathi: a little more line height so matras (ि ी ु ू) are never cut */
{'.stApp p, .stApp div, .stApp span, .stApp label, .stApp summary { line-height: 1.7; }' if DEV else ''}
/* Streamlit's own "Running ..." status is replaced by our loader */
[data-testid="stStatusWidget"] {{ display: none !important; }}

/* soft staggered fade when the language changes (each block ~40 ms after the previous) */
.fx {{ animation: fxIn .42s cubic-bezier(.22,.61,.36,1) both; animation-delay: calc(var(--i, 0) * 40ms); }}
@keyframes fxIn {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{ .fx {{ animation: none; }} }}
</style>
""", unsafe_allow_html=True)


def fx(html, i=0):
    """Wrap a block so it fades in (staggered) and uses the right font for its language."""
    return f'<div class="fx" lang="{lang}" style="--i:{i}">{html}</div>'


def speak_button(text, key="speak", speak_lang=None):
    """🔊 button that reads `text` aloud, only when tapped. Always shown, in every language.
    speak_lang: language of the text if it differs from the chosen one (e.g. a Marathi answer)."""
    sl = speak_lang if speak_lang in LANGS else lang
    req = ss.get(key)          # set by the button when the browser had no voice: {"n": request id}
    audio = None
    if isinstance(req, dict) and req.get("n"):
        audio = {"n": req["n"], "b64": tts.mp3_b64(text, sl)}
    speaker(text=text, lang=sl, speech=LANGS[sl]["speech"], label=t("speak", lang),
            fail=t("speak_fail", lang), audio=audio, key=key, default=None)


@st.cache_resource(show_spinner=False)
def ai_engine():
    """Starts loading the AI model in a background thread, once, when the app starts.
    The farmer can log in and look around while torch and the model load."""
    box = {"ready": False, "error": None}

    def work():
        try:
            import image_models                    # torch etc. (slow). No model is loaded yet:
            box["core"] = image_models             # that happens when the first photo is checked
            box["ready"] = True
        except Exception as e:                     # e.g. best_model.pth missing
            box["error"] = repr(e)

    threading.Thread(target=work, name="load-ai", daemon=True).start()
    return box


def _clean(v):
    return str(v).strip().strip('"').strip("'").strip() if v else None


def gemini_key():
    """(key, model, where it was found). Looks in Streamlit secrets (top level, or inside any
    [section]), then in environment variables. Never shown on screen."""
    import os
    try:
        sec = st.secrets.to_dict()
    except Exception:                         # no secrets file at all
        sec = {}
    found = {}
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL"):
        v, where = sec.get(name), "secrets"
        if not v:                              # e.g. [gemini] GEMINI_API_KEY = "..."
            for sect, vals in sec.items():
                if isinstance(vals, dict):
                    for k2, v2 in vals.items():
                        if k2.upper() in (name, name.replace("GEMINI_", "")) and v2:
                            v, where = v2, f"secrets [{sect}]"
        if not v and os.environ.get(name):
            v, where = os.environ[name], "environment"
        found[name] = (_clean(v), where if v else None)
    key, where = found["GEMINI_API_KEY"] if found["GEMINI_API_KEY"][0] else found["GOOGLE_API_KEY"]
    return key, found["GEMINI_MODEL"][0], where


def secret(name):
    """One value from Streamlit secrets or environment variables, or None."""
    import os
    try:
        v = st.secrets.get(name)
    except Exception:
        v = None
    return _clean(v or os.environ.get(name))


def groq_settings():
    """(Groq key, model). Never shown on screen."""
    return secret("GROQ_API_KEY"), secret("GROQ_MODEL")


def search_backend():
    import os
    try:
        v = st.secrets.get("SEARCH_BACKEND")
    except Exception:
        v = None
    return _clean(v or os.environ.get("SEARCH_BACKEND")) or "auto"


@st.cache_resource(show_spinner=False)
def kb_engine():
    """Kisan Mitra's search, once, when the app starts. Keyword search is ready at once; the better
    search (our Hugging Face Space, or keyword search without EMBED_SPACE) loads in the background."""
    box = {"ready": False, "error": None}

    def work():
        try:
            import kisan_kb
            kisan_kb.documents(); kisan_kb._bm25()
            box["ready"] = True
            kisan_kb.warm_up(secret("EMBED_SPACE"), search_backend(), secret("HF_TOKEN"))
        except Exception as e:
            box["error"] = repr(e)

    threading.Thread(target=work, name="load-kisan-mitra", daemon=True).start()
    return box


# The AI model (torch) and Kisan Mitra's search are slow to load and would slow down the very first
# page. So they start only after the 3D farm says it is on screen ("loaded"), or when the farmer
# leaves the login page, whichever comes first.
if not ss.get("engines_started") and ((isinstance(ev, dict) and ev.get("loaded")) or ss.page != "login"):
    ss.engines_started = True
if ss.get("engines_started"):
    ai = ai_engine()
    kb_engine()
else:
    ai = {"ready": False, "error": None}

# ---------------- first-load card: logo + "Loading your farm…" ----------------
# It sits UNDER the farm frame: the farm is see-through until its first picture is drawn, then it
# fades in and covers this card. So no message is needed to hide it, and it never flashes again.
_boot_langs = [lang] if ss.lang_chosen else list(LANGS)
_boot_lines = "".join(f'<span lang="{l}">{t("loading_farm", l)}</span>' for l in _boot_langs)
st.markdown(f"""
<style>
.stApp [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:has(.kg-boot) {{ z-index: 0; height: 0; margin: 0 0 -1rem; }}
.kg-boot {{ position: fixed; inset: 0; display: grid; place-items: center; pointer-events: none; padding: 16px; }}
.kg-boot-card {{ display: flex; flex-direction: column; align-items: center; gap: 10px; text-align: center;
  background: rgba(255,250,240,.78); -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px);
  border: 1px solid rgba(90,60,30,.16); border-radius: 26px; padding: 22px 30px 20px; box-shadow: 0 18px 44px rgba(60,35,10,.18);
  animation: kgBootIn .5s ease both .15s; }}
.kg-boot-brand {{ display: flex; align-items: center; gap: 10px; font: 700 22px Poppins, "Noto Sans Devanagari", sans-serif; color: #2b2116; }}
.kg-boot-brand svg {{ width: 34px; height: 34px; }}
.kg-boot-sprout {{ width: 56px; height: 56px; overflow: visible; }}
.kg-boot-sprout .stem {{ stroke-dasharray: 30; stroke-dashoffset: 30; animation: kgStem 2.4s ease-in-out infinite; }}
.kg-boot-sprout .lf {{ transform-box: fill-box; transform: scale(0); animation: kgLeaf 2.4s ease-in-out infinite; }}
.kg-boot-sprout .lf.l {{ transform-origin: 100% 100%; }} .kg-boot-sprout .lf.r {{ transform-origin: 0 100%; animation-delay: .15s; }}
.kg-boot-msg {{ display: flex; flex-direction: column; gap: 2px; font: 500 15px/1.6 Poppins, "Noto Sans Devanagari", sans-serif; color: #5c4a36; }}
.kg-boot-msg span:lang(hi), .kg-boot-msg span:lang(mr) {{ font-family: "Noto Sans Devanagari", Poppins, sans-serif; }}
.kg-boot-dots {{ display: flex; gap: 6px; margin-top: 2px; }}
.kg-boot-dots i {{ width: 7px; height: 7px; border-radius: 50%; background: #2f8f3a; opacity: .25; animation: kgDot 1.2s ease-in-out infinite; }}
.kg-boot-dots i:nth-child(2) {{ animation-delay: .2s; }} .kg-boot-dots i:nth-child(3) {{ animation-delay: .4s; }}
@keyframes kgBootIn {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes kgStem {{ 0% {{ stroke-dashoffset: 30; }} 35%, 85% {{ stroke-dashoffset: 0; }} 100% {{ stroke-dashoffset: 0; opacity: 0; }} }}
@keyframes kgLeaf {{ 0%, 30% {{ transform: scale(0); }} 50%, 85% {{ transform: scale(1); }} 100% {{ transform: scale(1); opacity: 0; }} }}
@keyframes kgDot {{ 0%, 100% {{ opacity: .25; transform: translateY(0); }} 50% {{ opacity: 1; transform: translateY(-3px); }} }}
@media (prefers-color-scheme: dark) {{
  .kg-boot-card {{ background: rgba(32,24,16,.74); border-color: rgba(255,230,190,.16); }}
  .kg-boot-brand {{ color: #f7efe2; }} .kg-boot-msg {{ color: #e2d3bd; }}
}}
@media (prefers-reduced-motion: reduce) {{
  .kg-boot-card, .kg-boot-dots i {{ animation: none; }} .kg-boot-dots i {{ opacity: .6; }}
  .kg-boot-sprout .stem, .kg-boot-sprout .lf {{ animation: none; stroke-dashoffset: 0; transform: none; }}
}}
</style>
<div class="kg-boot" role="status" aria-live="polite">
  <div class="kg-boot-card">
    <div class="kg-boot-brand"><svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="16" r="15" fill="#2f8f3a"/><path d="M16 25V13" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/><path d="M16 15c-5 0-7-3-7-7 5 0 7 3 7 7zM16 18c4.5 0 6.5-2.6 6.5-6.2-4.5 0-6.5 2.6-6.5 6.2z" fill="#c8f08f"/></svg><span lang="{lang if ss.lang_chosen else 'en'}">{t("brand", lang) if ss.lang_chosen else t("brand", "en")}</span></div>
    <svg class="kg-boot-sprout" viewBox="0 0 56 56" aria-hidden="true">
      <ellipse cx="28" cy="50" rx="18" ry="4" fill="#7a5236" opacity=".35"/>
      <path class="stem" d="M28 50 V22" stroke="#2f8f3a" stroke-width="3" stroke-linecap="round" fill="none"/>
      <path class="lf l" d="M28 30 C20 30 14 25 13 17 C21 17 27 22 28 30 Z" fill="#5fae3f"/>
      <path class="lf r" d="M28 26 C35 26 41 22 42 14 C34 14 29 19 28 26 Z" fill="#8bc34a"/>
    </svg>
    <div class="kg-boot-msg">{_boot_lines}</div>
    <div class="kg-boot-dots" aria-hidden="true"><i></i><i></i><i></i></div>
  </div>
</div>""", unsafe_allow_html=True)

# ---------------- the 3D farm (always right after the card, so it never reloads) ----------------
farm_scene(ui=i18n.ui_table(), langs=LANGS, lang=lang, chosen=ss.lang_chosen,
           page=ss.page, name=ss.name, ack=ss.last_event, audio=ss.get("farm_audio"),
           key="farm", default=None)

if ss.page not in ("work", "ask"):
    # Login and Home live entirely inside the farm. Nothing else to draw.
    # stMain lets clicks fall through to the farm, but the farm frame sits inside stMain,
    # so it must switch mouse/keyboard input back on for itself.
    st.markdown('<style>[data-testid="stMain"]{overflow:hidden!important;pointer-events:none}'
                'iframe[title*="farm_scene"]{pointer-events:auto!important}</style>', unsafe_allow_html=True)
    st.stop()

# =====================================================================
# CHECK CROP page — glass cards on the blurred farm still (the farm frame shows it behind)
# =====================================================================
st.markdown("""
<style>
:root {
  --kg-glass: rgba(255,250,240,.82); --kg-quiet: rgba(255,250,240,.62); --kg-ink: #2b2116; --kg-soft: #6d5a45;
  --kg-line: rgba(90,60,30,.18); --kg-field: rgba(255,253,248,.9); --kg-track: rgba(90,60,30,.14);
  --kg-green: #2f8f3a; --kg-green2: #25702e; --kg-red: #c0533a; --kg-dash: #b99b78;
}
@media (prefers-color-scheme: dark) { :root {
  --kg-glass: rgba(32,24,16,.80); --kg-quiet: rgba(32,24,16,.58); --kg-ink: #f7efe2; --kg-soft: #d9c8b0;
  --kg-line: rgba(255,230,190,.18); --kg-field: rgba(42,32,23,.9); --kg-track: rgba(255,230,190,.14); --kg-dash: #7d6448; --kg-red: #e98a6f;
} }
/* room below the farm's top bar (logo + language) so nothing slides under it */
[data-testid="stMainBlockContainer"] { max-width: 1000px; padding: 1.1rem 1rem 3rem !important; }
.stApp [data-testid="stMain"] p, .stApp [data-testid="stMain"] li, .stApp [data-testid="stMain"] span { color: var(--kg-ink); }

/* the glass card: same look as the login card */
.st-key-upload_card, .st-key-result_card, .st-key-ask_card {
  background: var(--kg-glass); -webkit-backdrop-filter: blur(14px) saturate(1.2); backdrop-filter: blur(14px) saturate(1.2);
  border: 1px solid var(--kg-line); border-radius: 24px; padding: 26px; box-shadow: 0 20px 50px rgba(60,35,10,.22);
  color: var(--kg-ink); animation: kgRise .5s ease both;
}
@keyframes kgRise { from { opacity: 0; transform: translateY(14px); } to { opacity: 1; transform: none; } }
.kg-h { font-size: 26px; font-weight: 700; line-height: 1.25; margin: 0 0 6px; color: var(--kg-ink); }
.kg-sub { font-size: 15px; color: var(--kg-soft) !important; margin: 0 0 4px; }
.kg-label { font-size: 13px; font-weight: 600; color: var(--kg-soft) !important; text-transform: uppercase; letter-spacing: .06em; margin: 0 0 6px; }

/* back button: glass pill */
.st-key-back_home button {
  background: var(--kg-glass) !important; -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px);
  border: 1px solid var(--kg-line) !important; color: var(--kg-ink) !important; border-radius: 999px !important;
  min-height: 44px; padding: 0 18px !important; font-weight: 600 !important; box-shadow: 0 8px 24px rgba(60,35,10,.15);
}
.st-key-back_home button p { color: var(--kg-ink) !important; font-weight: 600; }

/* drop zone: dashed, like the design's photo box */
[data-testid="stFileUploaderDropzone"] {
  background: var(--kg-field) !important; border: 2px dashed var(--kg-dash) !important; border-radius: 18px !important;
  padding: 22px !important; min-height: 96px; justify-content: center;
}
[data-testid="stFileUploaderDropzone"] button[data-testid="stBaseButton-secondary"],
.st-key-open_camera button, .st-key-go_check button, .st-key-to_normal button, .st-key-to_normal_err button, [data-testid="stCameraInputButton"] {
  background: var(--kg-green) !important; color: #fff !important; border: 0 !important; border-radius: 14px !important;
  min-height: 48px; padding: 0 22px !important; box-shadow: 0 6px 16px rgba(47,143,58,.28);
}
.st-key-open_camera button p, .st-key-go_check button p, .st-key-to_normal button p, .st-key-to_normal_err button p { color: #fff !important; font-weight: 600; }
.st-key-ask_disease button { background: var(--kg-field) !important; border: 1px solid var(--kg-line) !important; border-radius: 999px !important; min-height: 44px; margin-top: 4px; }
.st-key-ask_disease button p { color: var(--kg-ink) !important; font-weight: 600; }
.st-key-close_camera button { background: transparent !important; border: 1px solid var(--kg-line) !important; border-radius: 999px !important; }
.st-key-close_camera button p { color: var(--kg-soft) !important; }
[data-testid="stFileUploaderFile"] { color: var(--kg-ink); }

/* small loader in our style */
.kg-loader { display: inline-flex; align-items: center; gap: 10px; padding: 10px 16px; border-radius: 999px; margin-top: 12px;
  background: var(--kg-field); border: 1px solid var(--kg-line); color: var(--kg-ink); font-weight: 600; font-size: 15px; }
.kg-spin { width: 16px; height: 16px; border-radius: 50%; border: 2.5px solid var(--kg-green); border-right-color: transparent; animation: kgSpin .8s linear infinite; }
@keyframes kgSpin { to { transform: rotate(360deg); } }
.kg-note { font-size: 14px; color: var(--kg-soft) !important; margin: 12px 0 0; }
.kg-err { color: var(--kg-red) !important; font-weight: 600; }

/* result */
.kg-banner { border-radius: 16px; padding: 14px 16px; margin-bottom: 14px; border: 1px solid var(--kg-line); }
.kg-banner.bad { background: color-mix(in srgb, var(--kg-red) 12%, transparent); border-left: 4px solid var(--kg-red); }
.kg-banner.good { background: color-mix(in srgb, var(--kg-green) 14%, transparent); border-left: 4px solid var(--kg-green); }
.kg-banner .d { font-size: 22px; font-weight: 700; line-height: 1.3; color: var(--kg-ink); }
.kg-banner .c { font-size: 14px; color: var(--kg-soft) !important; margin-top: 2px; }
.kg-conf { display: flex; justify-content: space-between; align-items: baseline; font-size: 14px; font-weight: 600; color: var(--kg-soft); }
.kg-conf b { font-size: 20px; color: var(--kg-ink); }
.kg-bar { height: 10px; border-radius: 999px; background: var(--kg-track); overflow: hidden; margin: 6px 0 14px; }
.kg-bar i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, #8bc34a, var(--kg-green)); }
.kg-bar.sm { height: 7px; margin: 4px 0 10px; }
.kg-treat { background: var(--kg-field); border: 1px solid var(--kg-line); border-radius: 16px; padding: 14px 16px; margin-bottom: 10px; }
.kg-treat .t { font-size: 15px; line-height: 1.65; color: var(--kg-ink); font-weight: 500; }
.kg-top3 { margin-top: 6px; }
.kg-top3 summary { cursor: pointer; font-size: 14px; font-weight: 600; color: var(--kg-soft); padding: 6px 0; }
.kg-top3 .r { font-size: 14px; color: var(--kg-ink); display: flex; justify-content: space-between; gap: 8px; }
.st-key-result_card [data-testid="stImage"] img { border-radius: 14px; border: 1px solid var(--kg-line); }
.kg-cap { font-size: 13px; font-weight: 600; color: var(--kg-soft) !important; text-align: center; margin: 6px 0 0; }

/* quieter sections below */
.kg-quiet { background: var(--kg-quiet); -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px); border: 1px solid var(--kg-line);
  border-radius: 20px; padding: 18px 20px; margin-top: 18px; }
.kg-quiet h3 { font-size: 15px; font-weight: 700; margin: 0 0 12px; padding: 0; color: var(--kg-ink); }
.kg-steps { display: grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap: 12px; }
.kg-step .n { font-size: 13px; font-weight: 700; color: var(--kg-green); }
.kg-step .h { font-size: 14px; font-weight: 600; color: var(--kg-ink); margin: 2px 0; }
.kg-step .p { font-size: 13px; line-height: 1.55; color: var(--kg-soft) !important; }
.kg-facts { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.kg-facts span { font-size: 12.5px; color: var(--kg-soft) !important; border: 1px solid var(--kg-line); border-radius: 999px; padding: 3px 10px; }
.kg-crops { display: flex; flex-wrap: wrap; gap: 8px; }
.kg-crops span { font-size: 13.5px; color: var(--kg-ink); background: var(--kg-field); border: 1px solid var(--kg-line); border-radius: 999px; padding: 5px 12px; white-space: nowrap; }
.kg-foot { text-align: center; font-size: 12.5px; line-height: 1.8; color: var(--kg-soft) !important; margin-top: 18px; }
@media (max-width: 760px) {
  .st-key-upload_card, .st-key-result_card, .st-key-ask_card { padding: 18px; border-radius: 20px; }
  .kg-h { font-size: 22px; } .kg-banner .d { font-size: 19px; }
  .kg-steps { grid-template-columns: minmax(0,1fr); }
}
@media (prefers-reduced-motion: reduce) { .kg-spin { animation: none; } .st-key-upload_card, .st-key-result_card { animation: none; } }
</style>""" + f"""
<style>
/* Streamlit's camera buttons, in the chosen language */
[data-testid="stCameraInputButton"] {{ font-size: 0 !important; }}
[data-testid="stCameraInputButton"]::after {{ content: "{css_text(t('take_photo', lang))}"; font-size: 15px; font-weight: 600; }}
[data-testid="stCameraInputButton"]:has(svg)::after {{ content: "{css_text(t('retake_photo', lang))}"; }}
</style>""", unsafe_allow_html=True)


def loader(text):
    return f'<div class="kg-loader" role="status"><span class="kg-spin" aria-hidden="true"></span>{text}</div>'


def strip(s):
    """'🎯 Confidence' -> 'Confidence' (drops a leading emoji from older labels)."""
    return s.split(" ", 1)[1] if s[:1] and not s[:1].isalnum() and " " in s else s


def back_to_farm():
    ss.page = "home"   # the farm page sees this and shows the home card again


st.button(t("back_home", lang), key="back_home", on_click=back_to_farm)

# ---------- "Ask a question": Kisan Mitra, the farming assistant ----------
if ss.page == "ask":
    import html as _html
    import re as _re
    import kisan_answer

    st.markdown("""<style>
    [class*="st-key-bot_"], [class*="st-key-me_"] { border-radius: 20px; padding: 14px 18px; margin: 10px 0;
      border: 1px solid var(--kg-line); -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px); }
    [class*="st-key-bot_"] { background: var(--kg-glass); box-shadow: 0 10px 30px rgba(60,35,10,.16); margin-right: 8%; width: 92% !important; }
    [class*="st-key-me_"] { background: color-mix(in srgb, var(--kg-green) 18%, var(--kg-glass)); margin-left: 18%; width: 82% !important; }
    [class*="st-key-bot_"] p, [class*="st-key-bot_"] li, [class*="st-key-me_"] p { font-size: 16px; line-height: 1.65; color: var(--kg-ink) !important; }
    .kg-who { font-size: 12.5px; font-weight: 700; color: var(--kg-soft) !important; text-transform: uppercase; letter-spacing: .05em; margin: 0 0 4px; }
    .kg-src { margin-top: 6px; font-size: 13.5px; }
    .kg-src summary { cursor: pointer; font-weight: 600; color: var(--kg-soft); }
    .kg-src ol { margin: 6px 0 0 18px; padding: 0; } .kg-src li { color: var(--kg-soft) !important; font-size: 13.5px; margin: 2px 0; }
    .st-key-chips button, .st-key-chips2 button { background: var(--kg-field) !important; border: 1px solid var(--kg-line) !important;
      border-radius: 999px !important; min-height: 42px; }
    .st-key-chips button p, .st-key-chips2 button p { color: var(--kg-ink) !important; font-size: 14px !important; }
    .st-key-clear_disease button { background: transparent !important; border: 1px solid var(--kg-line) !important; border-radius: 999px !important; }
    .st-key-clear_disease button p { color: var(--kg-soft) !important; font-size: 13.5px !important; }
    .st-key-new_chat button { background: var(--kg-green) !important; border: 0 !important; border-radius: 999px !important;
      min-height: 44px; padding: 0 22px !important; box-shadow: 0 6px 16px rgba(47,143,58,.28); }
    .st-key-new_chat button p { color: #fff !important; font-weight: 600; }
    [class*="st-key-opts_"] button { background: var(--kg-field) !important; border: 2px solid var(--kg-green) !important;
      border-radius: 999px !important; min-height: 42px; height: auto; }
    [class*="st-key-opts_"] button p { color: var(--kg-ink) !important; font-weight: 600; white-space: normal; }
    .kg-buy { background: var(--kg-field); border: 1px solid var(--kg-line); border-radius: 18px; padding: 14px 18px; margin: 10px 0; }
    .kg-buy a { color: var(--kg-green) !important; font-weight: 600; }
    .kg-shops { margin: 4px 0 8px 18px; padding: 0; } .kg-shops li { margin: 8px 0; color: var(--kg-ink) !important; }
    .kg-about { display: inline-block; background: color-mix(in srgb, var(--kg-green) 15%, transparent); border: 1px solid var(--kg-line);
      border-radius: 999px; padding: 6px 14px; font-size: 14px; font-weight: 600; color: var(--kg-ink); margin: 4px 0; }
    /* only the page area scrolls, below the farm's top bar; so nothing hides under the bar */
    [data-testid="stAppViewContainer"] { height: 100vh; height: 100dvh; overflow: hidden !important; }
    [data-testid="stMain"] { overflow-x: hidden !important; overflow-y: auto !important; overscroll-behavior: contain; }
    [data-testid="stMainBlockContainer"] { padding-top: 1.6rem !important; padding-bottom: 1.5rem !important; }
    [data-testid="stBottom"], [data-testid="stBottom"] > div { background: transparent !important; }
    [data-testid="stBottomBlockContainer"] { max-width: 1120px; padding: 4px 1rem 8px !important; }
    .st-key-dock { background: var(--kg-glass); border: 1px solid var(--kg-line); border-radius: 22px; padding: 8px 10px;
      gap: .35rem !important; max-height: 60dvh; overflow-y: auto; -webkit-backdrop-filter: blur(14px); backdrop-filter: blur(14px); }
    .kg-web { margin-top: 8px; font-size: 13.5px; border-top: 1px dashed var(--kg-line); padding-top: 6px; color: var(--kg-ink); }
    .kg-web a { color: var(--kg-green) !important; overflow-wrap: anywhere; }
    [class*="st-key-me_"], .kg-buy { scroll-margin-top: 12px; }
    @media (max-width: 760px) {
      .st-key-chips [data-testid="stHorizontalBlock"] { flex-direction: row !important; flex-wrap: nowrap !important; overflow-x: auto; gap: 6px; }
      .st-key-chips [data-testid="stColumn"] { flex: 0 0 auto !important; width: auto !important; min-width: 0 !important; }
      .st-key-chips button p { white-space: nowrap; }
    }
    .kg-debug { font: 12.5px/1.5 ui-monospace, Consolas, monospace; white-space: pre-wrap; background: var(--kg-field);
      border: 1px dashed var(--kg-dash); border-radius: 14px; padding: 12px 14px; color: var(--kg-ink) !important; }
    </style>""", unsafe_allow_html=True)

    kb = kb_engine()
    ss.setdefault("chat", [])
    ss.setdefault("chat_disease", None)

    # The question box lives in Streamlit's bottom bar, so it is always on screen. The bar is filled
    # first (its values are needed below); the messages are drawn above it, oldest first.
    asked, about_leaf = ss.pop("tapped", None), False      # "tapped": a follow-up choice button
    if asked:
        ss.buy = None
    with st._bottom:
      with st.container(key="dock"):
        if ss.chat_disease:
            crop_n, dis_n, healthy_n = i18n.describe(ss.chat_disease, lang)
            name = f"{crop_n} — {t('healthy_title', lang) if healthy_n else dis_n}"
            st.markdown(f'<span class="kg-about">🌿 {t("chat_about", lang)}: {_html.escape(name)}</span>', unsafe_allow_html=True)
            st.button("✕ " + t("chat_clear_disease", lang), key="clear_disease", on_click=lambda: ss.update(chat_disease=None))
        # quick question chips, in the chosen language
        with st.container(key="chips"):
            cols = st.columns(3)
            for i, col in enumerate(cols, 1):
                if col.button(t(f"chip_q{i}", lang), key=f"chip{i}", use_container_width=True):
                    asked = t(f"chip_q{i}", lang)
        if ss.chat_disease:
            with st.container(key="chips2"):
                if st.button(t("chip_disease", lang), key="chip_dis", use_container_width=True):
                    asked, about_leaf = t("chip_disease", lang), True
        # a voice note file (📎) or a recording: turn it into text and put it in the box
        last = ss.get("mic")
        note = last.get("audio") if isinstance(last, dict) else None
        data, mime, audio_id = None, "audio/wav", None
        rec = ss.get("voice_rec")
        if note and last.get("n") != ss.get("note_done"):
            ss.note_done = audio_id = last["n"]
            data = base64.b64decode(note)
            mime = {"mp3": "audio/mp3", "m4a": "audio/mp4", "ogg": "audio/ogg", "opus": "audio/ogg"}.get(last.get("ext"), "audio/wav")
        elif rec is not None and rec.file_id != ss.get("rec_done"):
            ss.rec_done = audio_id = rec.file_id
            data = rec.getvalue()
        if audio_id:
            key, model_name, _ = gemini_key()
            with st.spinner(t("mic_writing", lang)):
                words = kisan_answer.transcribe(key, model_name, data, lang, mime)
            ss.rec_failed = not words
            if words:
                ss.box_fill = {"n": audio_id, "text": words}
        # the question box (with 🎤 inside): nothing is sent until the farmer presses Ask
        mic_val = mic(lang=lang, speech=LANGS[lang]["speech"], label=t("mic_btn", lang), listening=t("mic_listen", lang),
                      unsupported=t("mic_unsupported", lang), denied=t("mic_denied", lang), again=t("mic_again", lang),
                      missing=t("mic_missing", lang), placeholder=t("chat_ph", lang), ask=t("ask_btn", lang),
                      shops=t("buy_btn", lang), locWait=t("loc_wait", lang), locDenied=t("loc_denied", lang),
                      locFailed=t("loc_failed", lang), attach=t("upload_note", lang), tooBig=t("note_big", lang), fill=ss.get("box_fill"), key="mic", default=None)
        val = mic_val if isinstance(mic_val, dict) else {}
        if val:
            ss.no_mic = bool(val.get("nomic"))
        if val.get("text") and val.get("n") != ss.get("mic_done"):
            ss.mic_done = val["n"]
            asked = val["text"]
            ss.box_fill = None
        if asked:
            ss.buy = None
            ss.rec_failed = False
        if not ss.get("no_mic"):
            with st.popover("⏺", help=t("mic_backup", lang)):
                st.audio_input(t("mic_backup", lang), key="voice_rec")
        if ss.get("rec_failed"):
            st.markdown(f'<p class="kg-note kg-err">{t("note_failed", lang)}</p>', unsafe_allow_html=True)

    with st.container(key="ask_card"):
        st.markdown(fx(f'<div class="kg-h">🌾 {t("kisan_title", lang)}</div><p class="kg-sub">{t("kisan_sub", lang)}</p>', 0),
                    unsafe_allow_html=True)
        if not kb["ready"]:
            if kb["error"]:
                st.markdown(f'<p class="kg-note kg-err">{t("kb_error", lang)}</p>', unsafe_allow_html=True)
            else:
                st.markdown(loader(t("kb_loading", lang)), unsafe_allow_html=True)

                @st.fragment(run_every=1.0)
                def wait_for_kb():
                    if kb["ready"] or kb["error"]:
                        st.rerun()
                wait_for_kb()

    question = (asked or "").strip()
    chat_area = st.container()

    def shown(msg):
        """(text, options, language) to show: the original, or its translation after a language switch."""
        if msg.get("ui", lang) != lang:
            msg["switched"] = True       # from now on this message follows the chosen language
        done = msg.get("tr", {}).get(lang) if msg.get("switched") else None
        if done:
            return done["text"], done["options"], lang
        return msg["text"], msg.get("options"), msg.get("lang", lang)

    def translate_chat():
        """Translate the earlier messages into the chosen language: once each, then kept in the message."""
        todo = []
        for msg in ss.chat:
            shown(msg)
            if (msg.get("switched") and msg.get("lang", lang) != lang and lang not in msg.get("tr", {})
                    and time.time() - msg.get("tr_failed", {}).get(lang, 0) > 60):   # AI was off: wait a minute
                todo.append(msg)
        if not todo:
            return
        key, model_name, _ = gemini_key()
        groq_key, groq_model = groq_settings()
        target = lang

        def one(msg):
            return kisan_answer.translate(msg["text"], msg.get("options"), msg.get("lang", "en"), target, msg["role"],
                                          key=key, model=model_name, groq_key=groq_key, groq_model=groq_model)
        wait = st.empty()
        wait.markdown(loader(t("chat_thinking", lang)), unsafe_allow_html=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            for msg, result in zip(todo, pool.map(one, todo)):
                if result:
                    msg.setdefault("tr", {})[target] = result
                else:
                    msg.setdefault("tr_failed", {})[target] = time.time()
        wait.empty()

    def show(i, msg):
        text, options, said_in = shown(msg)
        if msg["role"] == "user":
            with st.container(key=f"me_{i}"):
                st.markdown(f'<p class="kg-who">{t("chat_you", lang)}</p>', unsafe_allow_html=True)
                st.markdown(_html.escape(text))
            return
        with st.container(key=f"bot_{i}"):
            st.markdown(f'<p class="kg-who">🌾 {t("kisan_title", lang)}</p>', unsafe_allow_html=True)
            st.markdown(text)                                         # plain markdown, no HTML from the AI
            if msg.get("sources"):
                icon = {"disease": "🌿", "guide": "📘", "crop": "📘", "kcc": "📞"}
                items = "".join(f'<li>[{s["n"]}] {icon.get(s["kind"], "•")} {_html.escape(s["title"])}</li>' for s in msg["sources"])
                st.markdown(f'<details class="kg-src"><summary>{t("sources_lbl", lang)} ({len(msg["sources"])})</summary><ol style="list-style:none">{items}</ol></details>',
                            unsafe_allow_html=True)
            if msg.get("web"):
                links = "".join(f'<li><a href="{_html.escape(w["url"])}" target="_blank" rel="noopener noreferrer">'
                                f'{_html.escape(w["title"])}</a> — {_html.escape(w["site"])}</li>' for w in msg["web"])
                st.markdown(f'<div class="kg-web"><b>🌐 {t("web_label", said_in)}</b><ul>{links}</ul></div>',
                            unsafe_allow_html=True)
            spoken = _re.sub(r"\[\d+\]|\*\*|⚠️|#", "", text)
            speak_button(spoken, key=f"speak_chat_{i}_{said_in}", speak_lang=said_in)
            if options and i == len(ss.chat) - 1:     # only under the newest answer
                with st.container(key=f"opts_{i}", horizontal=True):
                    for n, choice in enumerate(options):
                        st.button(choice, key=f"opt_{i}_{n}", on_click=lambda c=choice: ss.update(tapped=c))

    with chat_area:
        history_box = st.container()
        live = st.empty()      # the question being answered
        busy = st.empty()
        if question and not kb["ready"]:      # keep the words in the box until Kisan Mitra is ready
            st.markdown(f'<p class="kg-note">{t("kb_loading", lang)}</p>', unsafe_allow_html=True)
            ss.box_fill = {"n": ss.get("mic_done") or question, "text": question[:500]}
        elif question:
            with live:
                with st.container(key="me_live"):      # own key: show() draws it again below
                    st.markdown(f'<p class="kg-who">{t("chat_you", lang)}</p>', unsafe_allow_html=True)
                    st.markdown(_html.escape(question[:500]))
            busy.markdown(loader(t("chat_thinking", lang)), unsafe_allow_html=True)
            key, model_name, _ = gemini_key()
            groq_key, groq_model = groq_settings()
            history = [(m["role"], m["text"]) for m in ss.chat]
            # the checked leaf is used ONLY for "Ask about this disease" (or "this disease" in the question);
            # every other question is searched on its own words
            this_dis = _re.search(r"this (disease|leaf|problem)|इस (रोग|बीमारी)|या रोग|ह्या रोग|हा रोग", question, _re.I)
            use_dis = ss.chat_disease if (about_leaf or this_dis) else None
            res = kisan_answer.answer(question, ui_lang=lang, key=key, model=model_name, disease_cls=use_dis,
                                      history=history, groq_key=groq_key, groq_model=groq_model,
                                      tavily_key=secret("TAVILY_API_KEY"))
            busy.empty()
            live.empty()
            ss.last_debug = {"question": question, "disease_used": use_dis, "mode": res["mode"],
                             "ai_reason": res.get("ai_reason"), "matches": res.get("matches", [])}
            # "lang": language of the words; "ui": language chosen when it was said
            ss.chat += [{"role": "user", "text": question[:500], "ui": lang,
                         "lang": kisan_answer.detect_lang(question, lang)},
                        {"role": "bot", "ui": lang, "text": res["text"], "sources": res["sources"], "lang": res["lang"], "web": res.get("web"),
                         "options": res.get("options")}]
        with history_box:
            translate_chat()
            for i, msg in enumerate(ss.chat):      # oldest at the top, newest at the bottom
                show(i, msg)
    # 📍 where to buy near me (OpenStreetMap)
    if "lat" in val and val.get("n") != ss.get("geo_done"):
        ss.geo_done = val["n"]
        import kisan_shops
        lat, lon = float(val["lat"]), float(val["lon"])
        busy = st.empty()
        busy.markdown(loader(t("buy_searching", lang)), unsafe_allow_html=True)
        try:
            ss.buy = kisan_shops.where_to_buy(lat, lon)
        except Exception:
            ss.buy = {"error": True, "maps": kisan_shops.maps_search_link(lat, lon),
                      "kvk_maps": kisan_shops.kvk_search_link(lat, lon), "shops": [], "kvk": []}
        busy.empty()
    if ss.get("buy"):
        b = ss.buy
        esc = _html.escape
        link = lambda url, text: f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(text)}</a>'
        rows = ""
        if b.get("error"):
            rows += f'<p class="kg-note kg-err">{t("buy_err", lang)}</p>'
        elif b["shops"]:
            rows += f'<p class="kg-label">{t("buy_title", lang)}</p><ol class="kg-shops">'
            for sp in b["shops"]:
                extra = " · ".join(x for x in (esc(sp["addr"]), esc(sp["phone"])) if x)
                rows += (f'<li><b>{esc(sp["name"])}</b> — {sp["km"]} km'
                         + (f'<br><span class="kg-note">{extra}</span>' if extra else "")
                         + f'<br>{link(sp["maps"], t("map_link", lang))}</li>')
            rows += "</ol>"
        else:
            rows += f'<p class="kg-note">{t("buy_none", lang)}</p>'
            if b["kvk"]:
                rows += f'<p class="kg-label">{t("kvk_title", lang)}</p><ol class="kg-shops">'
                for kv in b["kvk"]:
                    rows += f'<li><b>{esc(kv["name"])}</b> — {kv["km"]} km<br>{link(kv["maps"], t("map_link", lang))}</li>'
                rows += "</ol>"
            else:
                rows += f'<p>{link(b["kvk_maps"], "🏛️ " + t("kvk_search", lang))}</p>'
        rows += (f'<p>{link(b["maps"], "🗺️ " + t("buy_more", lang))}</p>'
                 f'<p class="kg-note">☎️ {t("buy_kcc", lang, kcc="1800-180-1551")}</p>'
                 f'<p class="kg-note" style="font-size:12px">{t("buy_note", lang)}</p>')
        st.markdown(f'<div class="kg-buy">{rows}</div>', unsafe_allow_html=True)
    # jump to the newest message (the farmer's last question stays visible above its answer)
    if ss.chat:
        target = "kg-buy" if ss.get("buy") else f"st-key-me_{len(ss.chat) - 2}"
        components.html(f"""<script>/* {len(ss.chat)} {ss.get('geo_done')} */
        setTimeout(() => {{ const el = window.parent.document.querySelector('.{target}');
          if (el) el.scrollIntoView({{behavior: 'smooth', block: 'start'}}); }}, 350);</script>""", height=0)

    if ss.chat:
        st.button("↺ " + t("chat_new", lang), key="new_chat", on_click=lambda: ss.update(chat=[]))

    if st.query_params.get("debug") == "1":      # hidden view for the app owner: add ?debug=1 to the link
        import kisan_kb
        key, model_name, where = gemini_key()
        k = kisan_kb.STATE
        lines = [f"search backend : {k['backend']}  ({k['status']})",
                 f"memory limit   : {k['memory_mb']} MB",
                 f"last search    : {k['last_search'] or '- (ask a question first)'}",
                 f"meaning index  : {k['embed_model'] or '-'}",
                 f"EMBED_SPACE    : {secret('EMBED_SPACE') or 'NOT SET'}",
                 f"HF_TOKEN       : " + ("found" if secret("HF_TOKEN") else "not set (small anonymous GPU quota)"),
                 f"search error   : {k['error'] or '-'}",
                 f"GROQ_API_KEY   : " + ("found" if groq_settings()[0] else "NOT FOUND"),
                 f"GROQ_MODEL     : {groq_settings()[1] or '(default) ' + kisan_answer.GROQ_DEFAULT}",
                 f"GEMINI_API_KEY : " + (f"found in {where} ({len(key)} characters, starts {key[:4]}…)" if key else "NOT FOUND"),
                 f"GEMINI_MODEL   : {model_name or '(default) ' + kisan_answer.DEFAULT_MODEL}",
                 f"last AI problem: {kisan_answer.LAST['reason'] or '-'}  {kisan_answer.LAST['detail'] or ''}",
                 f"last AI model  : {kisan_answer.LAST['model'] or '-'}"]
        dbg = ss.get("last_debug")
        if dbg:
            lines += ["", f"question       : {dbg['question']}", f"leaf disease   : {dbg['disease_used'] or '- (not used)'}",
                      f"answer mode    : {dbg['mode']}   ai_reason: {dbg['ai_reason'] or '-'}", "top 5 matches  :"]
            lines += [f"  {m['score']:.3f}  [{m['kind']}/{m['backend']}]  {m['title']}" for m in dbg["matches"]]
        with st.expander("🛠 debug"):
            st.markdown(f'<div class="kg-debug">{_html.escape(chr(10).join(lines))}</div>', unsafe_allow_html=True)
    st.stop()

# ---------- 1. the upload card ----------
ss.setdefault("camera", False)
ss["field_mode"] = ss.get("field_mode", True)      # on by default; kept when visiting other pages
with st.container(key="upload_card"):
    st.markdown(fx(f'<div class="kg-h">{t("check_title", lang)}</div><p class="kg-sub">{t("check_sub", lang)}</p>'
                   f'<p class="kg-note" style="margin:6px 0 2px">{t("drop_hint", lang)}</p>', 0), unsafe_allow_html=True)
    # The widget's own label stays fixed (so switching language keeps the photo); our words are above.
    uploaded_file = st.file_uploader("leaf photo", type=["jpg", "jpeg", "png"], key="leaf_photo", label_visibility="collapsed")
    shot = None
    if ss.camera:
        st.markdown(f'<p class="kg-note">💡 {t("cam_tips", lang)}</p>', unsafe_allow_html=True)
        shot = st.camera_input("leaf camera", key="leaf_cam", label_visibility="collapsed")
        st.button(t("close_camera", lang), key="close_camera", on_click=lambda: ss.update(camera=False))
    else:
        st.button(t("take_photo", lang), key="open_camera", on_click=lambda: ss.update(camera=True))
        st.markdown(f'<p class="kg-note">💡 {t("photo_tips", lang)}</p>', unsafe_allow_html=True)
    field_mode = st.toggle(t("field_mode", lang), key="field_mode")
    if ai["error"]:
        st.markdown(f'<p class="kg-note kg-err">{t("ai_error", lang)}</p>', unsafe_allow_html=True)
    elif not ai["ready"]:
        st.markdown(loader(t("ai_loading", lang)), unsafe_allow_html=True)

        @st.fragment(run_every=1.0)
        def wait_for_ai():   # checks every second; redraws the page once the AI is ready
            if ai["ready"] or ai["error"]:
                st.rerun()
        wait_for_ai()

source = shot or uploaded_file
image = None
if source:
    from PIL import Image, ImageOps          # small and quick; the heavy AI libraries load in the background
    try:
        image = ImageOps.exif_transpose(Image.open(source)).convert('RGB')     # phone photos: turn upright
        image.thumbnail((1024, 1024))      # a 12-megapixel phone photo would cost a lot of memory
    except Exception:
        st.markdown(f'<p class="kg-note kg-err">{t("err_read_image", lang)}</p>', unsafe_allow_html=True)

# ---------- 2. the result card ----------
if image is not None and ai["ready"]:
    core = ai["core"]
    with st.container(key="result_card"):
        # The prediction is worked out once per photo and mode, and remembered,
        # so switching language later is instant (same numbers, new words).
        cache_id = f'{getattr(source, "file_id", None) or getattr(source, "name", "photo")}|{field_mode}'
        if ss.get("result_id") != cache_id:
            busy = st.empty()
            busy.markdown(loader(t("analyzing", lang)), unsafe_allow_html=True)
            try:
                ss.result = core.check(image, field_mode)
                ss.result_id = cache_id
            except Exception as e:            # e.g. the field model could not be downloaded
                ss.result, ss.result_id, ss.model_error = None, None, repr(e)[:300]
            busy.empty()
        res = ss.result
        if not res:
            st.markdown(f'<p class="kg-note kg-err">{t("ai_error", lang)}</p>', unsafe_allow_html=True)
            if field_mode:
                st.button(t("check_normal", lang), key="to_normal_err", on_click=lambda: ss.update(field_mode=False))
            st.stop()
        used_field = res["model"] == "field"
        st.markdown(f'<span class="kg-about">🤖 {t("model_field" if used_field else "model_lab", lang)}</span>', unsafe_allow_html=True)
        pred, conf = res["pred"], res["conf"]
        crop, disease, healthy = i18n.describe(pred, lang)
        advice = i18n.treatment(pred, lang)

        if healthy:
            banner = (f'<div class="kg-banner good"><div class="d">✅ {crop} — {t("healthy_title", lang)}</div>'
                      f'<div class="c">{t("healthy_sub", lang)}</div></div>')
        else:
            banner = (f'<div class="kg-banner bad"><div class="d">⚠️ {disease}</div>'
                      f'<div class="c">{strip(t("crop_lbl", lang))}: {crop}</div></div>')
        top3_rows = "".join(
            f'<div class="r"><span>{i18n.label(c, lang)}</span><span>{p:.1f}%</span></div>'
            f'<div class="kg-bar sm"><i style="width:{p:.1f}%"></i></div>' for c, p in res["top3"])

        if used_field and conf < 60:      # only when the field model is unsure
            # It never saw 10 of the 38 classes and cannot recognise them (or tell that a crop is new to it):
            # a weak score is the only sign, so name all ten then.
            missing = core.NOT_IN_FIELD
            names = " · ".join(i18n.label(c, lang) for c in missing)
            st.markdown(f'<p class="kg-note"><b>{t("not_covered", lang)}</b><br>{names}</p>', unsafe_allow_html=True)
            st.button("🔬 " + t("check_normal", lang), key="to_normal", on_click=lambda: ss.update(field_mode=False))

        if conf < 50:          # a weak guess must not read like a diagnosis
            st.markdown(f'<p class="kg-note kg-err">⚠️ {t("unsure", lang)}</p>', unsafe_allow_html=True)

        text_col, img_col = st.columns([1.1, 1], gap="large")
        with text_col:
            st.markdown(fx(
                f'<p class="kg-label">{strip(t("analysis_title", lang))}</p>{banner}'
                f'<div class="kg-conf"><span>{strip(t("conf_lbl", lang))}</span><b>{conf:.1f}%</b></div>'
                f'<div class="kg-bar"><i style="width:{conf:.1f}%"></i></div>'
                f'<div class="kg-treat"><p class="kg-label">{strip(t("treatment_lbl", lang))}</p>'
                f'<div class="t">{advice}</div></div>', 1),
                unsafe_allow_html=True)
            title_words = f"{crop}, {t('healthy_title', lang)}" if healthy else f"{disease}, {crop}"
            speak_button(f"{title_words}. {strip(t('conf_lbl', lang))}: {conf:.0f}%. {advice}", key="speak_result")
            st.button("💬 " + t("ask_disease_btn", lang), key="ask_disease",
                      on_click=lambda c=pred: ss.update(page="ask", chat_disease=c))
            st.markdown(fx(f'<details class="kg-top3"><summary>{strip(t("top3_lbl", lang))}</summary>{top3_rows}</details>', 2),
                        unsafe_allow_html=True)
        with img_col:
            col_a, col_b = st.columns(2, gap="small")
            with col_a:
                st.image(image, use_container_width=True)
                st.markdown(f'<p class="kg-cap">{t("photo_lbl", lang)}</p>', unsafe_allow_html=True)
            with col_b:
                st.image(res["gradcam"], use_container_width=True)
                st.markdown(f'<p class="kg-cap">{t("heatmap_lbl", lang)}</p>', unsafe_allow_html=True)
            st.markdown(fx(f'<p class="kg-note">{t("gradcam_desc", lang)}</p>', 3), unsafe_allow_html=True)

if st.query_params.get("debug") == "1" and ai["ready"]:
    now, peak = ai["core"].memory_mb()
    with st.expander("🛠 debug", expanded=True):
        st.text(f"image model in memory : {ai['core'].loaded() or '- (none yet)'}\n"
                f"app memory now / peak : {now} / {peak} MB\n"
                f"last model error      : {ss.get('model_error', '-')}")

# ---------- 3. quieter sections: how it works, supported crops ----------
steps = "".join(
    f'<div class="kg-step"><div class="n">{t(f"step{i}_num", lang)}</div><div class="h">{t(f"step{i}_t", lang)}</div>'
    f'<div class="p">{t(f"step{i}_d", lang)}</div></div>' for i in (1, 2, 3))
facts = "".join(f'<span>{t("num_" + k, lang)} {t("stat_" + k, lang)}</span>' for k in ("acc", "cls", "imgs", "crops"))
st.markdown(fx(f'<div class="kg-quiet"><h3>{t("how_works", lang)}</h3><div class="kg-steps">{steps}</div>'
               f'<div class="kg-facts">{facts}</div></div>', 4), unsafe_allow_html=True)

pill_crops = [
    ("🍎", "Apple"), ("🌽", "Corn (maize)"), ("🍇", "Grape"), ("🥔", "Potato"), ("🍅", "Tomato"),
    ("🍑", "Peach"), ("🍒", "Cherry (including sour)"), ("🫐", "Blueberry"), ("🌶️", "Pepper, bell"),
    ("🍓", "Strawberry"), ("🌿", "Soybean"), ("🎃", "Squash"), ("🍊", "Orange"), ("🍇", "Raspberry")
]
crops_html = "".join(f'<span>{e} {i18n.crop_name(c, lang)}</span>' for e, c in pill_crops)
st.markdown(fx(f'<div class="kg-quiet"><h3>{t("supported_crops", lang)}</h3><div class="kg-crops">{crops_html}</div></div>', 5),
            unsafe_allow_html=True)
st.markdown(fx(f'<div class="kg-foot">{t("footer_text", lang)}</div>', 6), unsafe_allow_html=True)
