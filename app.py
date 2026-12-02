import streamlit as st
import streamlit.components.v1 as components
import json
import base64
from pathlib import Path

import i18n
import tts
from i18n import t

st.set_page_config(page_title="Krushi Guard", page_icon="🌿", layout="wide")

HERE = Path(__file__).parent
LANGS = i18n.languages()                       # {"en": {...}, "hi": {...}, "mr": {...}}
PAGES = ("login", "home", "work")

# The 3D growing farm (farm_component/index.html). It is a small web page inside the app.
# Streamlit sends it the texts + chosen language; it sends back what the farmer clicked.
farm_scene = components.declare_component("farm_scene", path=str(HERE / "farm_component"))
# Small 🔊 button (speaker_component/index.html): browser voice if there is one, else an MP3 from the server.
speaker = components.declare_component("speaker", path=str(HERE / "speaker_component"))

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


bg = get_base64_image("farm_still.jpg")   # still of our grown 3D farm, shown while the live farm loads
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
    background-image: url("data:image/jpeg;base64,{bg}");
    background-size: cover; background-position: center; background-attachment: fixed;
}}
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
/* "Back to my farm" button on the check-crop page */
.st-key-back_home button {{ background: rgba(255,250,240,0.92) !important; border: 1px solid rgba(60,120,80,0.45) !important;
    color: #1a3a28 !important; border-radius: 999px !important; min-height: 44px; font-weight: 600; margin-top: 0.4rem; }}

[data-testid="stHorizontalBlock"] {{
    background: transparent !important; border: none !important;
    box-shadow: none !important; padding: 0 !important; min-height: 0 !important;
}}
[data-testid="stHorizontalBlock"] > div {{
    background: transparent !important; border: none !important;
    box-shadow: none !important; min-height: 0 !important;
}}
[data-testid="stFileUploaderDropzoneInstructions"],
[data-testid="stFileUploader"] > div > div:nth-child(2) {{ display: none !important; }}
/* Streamlit's own "Browse files" button text, shown in the chosen language */
[data-testid="stFileUploaderDropzone"] button[data-testid="stBaseButton-secondary"] {{ font-size: 0 !important; }}
[data-testid="stFileUploaderDropzone"] button[data-testid="stBaseButton-secondary"]::after {{ content: "{css_text(t('browse_btn', lang))}"; font-size: 15px; font-weight: 600; line-height: 1.6; }}

.hero {{ text-align: center; padding: 1rem 0 0.8rem; }}
.hero-badge {{
    display: inline-block; background: rgba(255,250,240,0.85);
    border: 1px solid rgba(80,140,100,0.30); color: #2e6a44;
    font-size: 0.68rem; font-weight: 600; letter-spacing: 0.12em;
    padding: 0.25rem 1rem; border-radius: 999px; margin-bottom: 0.7rem; text-transform: uppercase;
}}
.hero h1 {{ font-size: 2.8rem; font-weight: 700; color: #1a3a28; margin: 0.2rem 0 0.3rem; letter-spacing: -0.03em; line-height: 1.3; text-shadow: 0 2px 20px rgba(255,255,255,0.9); }}
.hero h1 .g {{ color: #2e7d52; }}
.hero p {{ font-size: 0.95rem; color: #2a4636; margin-top: 0.2rem; font-weight: 500; text-shadow: 0 1px 10px rgba(255,255,255,0.9); }}
.stat-grid {{ display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 0.65rem; margin: 0.8rem 0; }}
.stat-card {{
    background: rgba(185,225,195,0.97); border: 1.5px solid rgba(60,120,80,0.45);
    border-top: 2px solid rgba(60,130,80,0.65); border-radius: 14px; padding: 0.85rem;
    text-align: center; box-shadow: 0 4px 16px rgba(0,80,40,0.10);
}}
.stat-number {{ font-size: 1.7rem; font-weight: 700; color: #1a4a28; }}
.stat-label {{ color: #2a4a30; font-size: 0.65rem; margin-top: 0.3rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; }}
.divider {{ border: none; border-top: 1px solid rgba(80,140,100,0.18); margin: 0.7rem 0; }}
.glass-panel {{
    background: rgba(185,225,195,0.97); border: 1.5px solid rgba(60,120,80,0.55);
    border-top: 2px solid rgba(60,130,80,0.75); border-radius: 18px;
    padding: 1.3rem; box-shadow: 0 8px 32px rgba(0,80,40,0.18); margin-bottom: 1rem;
}}
.panel-title {{ font-size: 0.85rem; font-weight: 700; color: #0e3018; margin-bottom: 0.8rem; padding-bottom: 0.5rem; border-bottom: 2px solid rgba(40,100,60,0.35); }}
.metric-row {{ display: grid; grid-template-columns: minmax(0,1fr) minmax(0,1fr); gap: 0.6rem; margin: 0.6rem 0; }}
.metric-card {{ background: rgba(140,195,120,0.55); border: 1.5px solid rgba(60,120,50,0.50); border-top: 2px solid rgba(60,120,50,0.70); border-radius: 12px; padding: 0.75rem 1rem; }}
.metric-label {{ font-size: 0.68rem; font-weight: 700; color: #1a3a10; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 0.25rem; }}
.metric-value {{ font-size: 1.3rem; font-weight: 800; color: #0d2008; overflow-wrap: anywhere; }}
.disease-banner {{ background: rgba(220,80,80,0.08); border: 1px solid rgba(200,80,80,0.22); border-left: 3px solid #d47070; border-radius: 0 10px 10px 0; padding: 0.8rem 1rem; margin-bottom: 0.8rem; }}
.healthy-banner {{ background: rgba(60,160,100,0.12); border: 1px solid rgba(60,160,100,0.28); border-left: 3px solid #4aaa78; border-radius: 0 10px 10px 0; padding: 0.8rem 1rem; margin-bottom: 0.8rem; }}
.banner-title {{ font-size: 0.98rem; font-weight: 700; color: #1a3228; }}
.banner-sub {{ font-size: 0.76rem; color: #2a4a20; margin-top: 0.2rem; font-weight: 600; }}
.treatment-box {{ background: rgba(160,200,120,0.35); border: 1px solid rgba(100,140,60,0.32); border-left: 3px solid #6aaa40; border-radius: 0 10px 10px 0; padding: 0.85rem 1rem; margin-top: 0.8rem; }}
.treatment-title {{ font-size: 0.65rem; color: #1a3010; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 0.3rem; }}
.treatment-text {{ font-size: 0.82rem; color: #1a3010; line-height: 1.65; font-weight: 600; }}
.pred-label {{ font-size: 0.82rem; font-weight: 700; color: #1e3a10; margin-bottom: 0.15rem; display: block; }}
.placeholder-box {{ background: rgba(185,225,195,0.80); border: 1.5px dashed rgba(60,120,80,0.40); border-radius: 14px; padding: 2.5rem 2rem; text-align: center; margin-top: 1rem; }}
.placeholder-text {{ font-size: 0.80rem; font-weight: 600; color: #1e4028; }}
[data-testid="stFileUploader"] label, [data-testid="stFileUploader"] label p {{ color: #1a3a10 !important; font-weight: 700 !important; font-size: 0.94rem !important; }}
[data-testid="stFileUploader"] {{ background: rgba(255,250,240,0.85); border-radius: 0 0 16px 16px; padding: 0.2rem 0.9rem 0.7rem; }}
.upload-label {{ background: rgba(255,250,240,0.85); border-radius: 16px 16px 0 0; padding: 0.7rem 0.9rem 0.3rem; color: #1a3a10; font-weight: 700; font-size: 0.94rem; margin-bottom: -1rem; }}
.steps-grid {{ display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 0.65rem; margin: 0.5rem 0 1rem; }}
.step-card {{ background: rgba(185,225,195,0.97); border: 1.5px solid rgba(60,120,80,0.35); border-top: 2px solid rgba(60,120,80,0.55); border-radius: 14px; padding: 0.9rem; box-shadow: 0 4px 14px rgba(0,80,40,0.10); }}
.step-number {{ font-size: 1.3rem; font-weight: 700; color: rgba(46,100,60,0.35); line-height: 1; }}
.step-title {{ font-size: 0.82rem; font-weight: 700; color: #1e4228; margin: 0.3rem 0 0.2rem; }}
.step-desc {{ font-size: 0.73rem; color: #1e4028; line-height: 1.55; font-weight: 500; }}
.crops-grid {{ display: grid; grid-template-columns: repeat(5,minmax(0,1fr)); gap: 0.5rem; margin: 0.5rem 0; }}
.crop-pill {{ background: rgba(185,225,195,0.97); border: 1.5px solid rgba(60,120,80,0.30); border-radius: 10px; padding: 0.55rem 0.3rem; text-align: center; font-size: 0.73rem; color: #1e4228; font-weight: 600; box-shadow: 0 2px 8px rgba(0,80,40,0.08); }}
.crop-emoji {{ font-size: 1.1rem; display: block; margin-bottom: 0.18rem; }}
.section-label {{ display: inline-block; font-size: 0.65rem; font-weight: 700; color: #1e3a18; letter-spacing: 0.12em; text-transform: uppercase; margin-bottom: 0.6rem; background: rgba(255,250,240,0.85); padding: 0.2rem 0.8rem; border-radius: 999px; }}
.gradcam-note {{ font-size: 0.72rem; color: #2a4a20; font-weight: 600; margin-top: 0.5rem; text-align: center; font-style: italic; }}
.footer {{ text-align: center; color: #1e3a18; padding: 1.2rem; font-size: 0.72rem; line-height: 1.9; border-top: 1px solid rgba(80,140,100,0.18); margin-top: 1rem; font-weight: 500; background: rgba(255,250,240,0.80); border-radius: 16px; }}
@media (max-width: 760px) {{
    .stat-grid {{ grid-template-columns: repeat(2,minmax(0,1fr)); }}
    .steps-grid {{ grid-template-columns: minmax(0,1fr); }}
    .crops-grid {{ grid-template-columns: repeat(3,minmax(0,1fr)); }}
    .hero h1 {{ font-size: 2.1rem; }}
}}
/* Hindi / Marathi: a little more line height so matras (ि ी ु ू) are never cut */
{'''.stApp p, .stApp div, .stApp span, .stApp label, .stApp summary { line-height: 1.7; }
.stat-number, .metric-value, .step-number { line-height: 1.4 !important; }
.stat-label, .metric-label, .treatment-title, .section-label, .hero-badge { font-size: 0.78rem !important; }''' if DEV else ''}

/* soft staggered fade when the language changes (each block ~40 ms after the previous) */
.fx {{ animation: fxIn .42s cubic-bezier(.22,.61,.36,1) both; animation-delay: calc(var(--i, 0) * 40ms); }}
@keyframes fxIn {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{ .fx {{ animation: none; }} }}
</style>
""", unsafe_allow_html=True)


def fx(html, i=0):
    """Wrap a block so it fades in (staggered) and uses the right font for its language."""
    return f'<div class="fx" lang="{lang}" style="--i:{i}">{html}</div>'


def pbar(pct, h=8):
    return (
        '<div style="background:rgba(60,120,80,0.18);border-radius:999px;'
        f'height:{h}px;overflow:hidden;margin:0.25rem 0 0.6rem;">'
        f'<div style="width:{pct:.1f}%;background:#2e7d52;height:100%;border-radius:999px;"></div>'
        '</div>'
    )


def speak_button(text, key="speak"):
    """🔊 button that reads `text` aloud, only when tapped. Always shown, in every language."""
    req = ss.get(key)          # set by the button when the browser had no voice: {"n": request id}
    audio = None
    if isinstance(req, dict) and req.get("n"):
        audio = {"n": req["n"], "b64": tts.mp3_b64(text, lang)}
    speaker(text=text, lang=lang, speech=LANGS[lang]["speech"], label=t("speak", lang),
            fail=t("speak_fail", lang), audio=audio, key=key, default=None)


# ---------------- the 3D farm (always first, so it never reloads) ----------------
farm_scene(ui=i18n.ui_table(), langs=LANGS, lang=lang, chosen=ss.lang_chosen,
           page=ss.page, name=ss.name, ack=ss.last_event, audio=ss.get("farm_audio"),
           key="farm", default=None)

if ss.page != "work":
    # Login and Home live entirely inside the farm. Nothing else to draw.
    # stMain lets clicks fall through to the farm, but the farm frame sits inside stMain,
    # so it must switch mouse/keyboard input back on for itself.
    st.markdown('<style>[data-testid="stMain"]{overflow:hidden!important;pointer-events:none}'
                'iframe[title*="farm_scene"]{pointer-events:auto!important}</style>', unsafe_allow_html=True)
    st.stop()

# =====================================================================
# CHECK CROP page (upload, results, Grad-CAM) — model code unchanged
# =====================================================================

# heavy libraries are loaded only here, so the login card appears quickly
import torch
import torch.nn as nn
import torchvision.transforms as transforms
import torchvision.models as models
from PIL import Image
import numpy as np
import cv2

@st.cache_resource
def load_model():
    with open('class_names.json') as f:
        class_names = json.load(f)
    model = models.resnet50(weights=None)
    model.fc = nn.Sequential(
        nn.Linear(2048, 512), nn.ReLU(), nn.Dropout(0.4), nn.Linear(512, 38)
    )
    model.load_state_dict(torch.load('best_model.pth', map_location='cpu'))
    model.eval()
    return model, class_names

def generate_gradcam(model, tensor, class_idx):
    gradients = []
    activations = []

    def backward_hook(module, grad_input, grad_output):
        gradients.append(grad_output[0])

    def forward_hook(module, input, output):
        activations.append(output)

    handle_f = model.layer4.register_forward_hook(forward_hook)
    handle_b = model.layer4.register_full_backward_hook(backward_hook)

    output = model(tensor)
    model.zero_grad()
    output[0, class_idx].backward()

    handle_f.remove()
    handle_b.remove()

    grads = gradients[0].detach()
    acts = activations[0].detach()
    weights = grads.mean(dim=[2, 3], keepdim=True)

    cam = (weights * acts).sum(dim=1, keepdim=True)
    cam = torch.relu(cam)
    cam = cam.squeeze().numpy()

    cam = cam - cam.min()
    if cam.max() > 0:
        cam = cam / cam.max()
    cam = (cam * 255).astype(np.uint8)

    cam_resized = cv2.resize(cam, (224, 224))
    heatmap = cv2.applyColorMap(cam_resized, cv2.COLORMAP_JET)
    heatmap = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)

    orig = tensor.squeeze().permute(1, 2, 0).numpy()
    orig = orig * np.array([0.229, 0.224, 0.225]) + np.array([0.485, 0.456, 0.406])
    orig = np.clip(orig * 255, 0, 255).astype(np.uint8)

    overlay = cv2.addWeighted(orig, 0.55, heatmap, 0.45, 0)
    return Image.fromarray(overlay)

transform = transforms.Compose([
    transforms.Resize(256), transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
])

model, class_names = load_model()


def back_to_farm():
    ss.page = "home"   # the farm page sees this and shows the home card again


st.button(t("back_home", lang), key="back_home", on_click=back_to_farm)

st.markdown(fx(f"""
<div class="hero">
    <div class="hero-badge">{t("badge_text", lang)}</div>
    <h1>{t("title_pre", lang)}<span class="g">{t("title_post", lang)}</span></h1>
    <p>{t("hero_sub", lang)}</p>
</div>
""", 0), unsafe_allow_html=True)

st.markdown(fx(f"""
<div class="stat-grid">
    <div class="stat-card"><div class="stat-number">{t("num_acc", lang)}</div><div class="stat-label">{t("stat_acc", lang)}</div></div>
    <div class="stat-card"><div class="stat-number">{t("num_cls", lang)}</div><div class="stat-label">{t("stat_cls", lang)}</div></div>
    <div class="stat-card"><div class="stat-number">{t("num_imgs", lang)}</div><div class="stat-label">{t("stat_imgs", lang)}</div></div>
    <div class="stat-card"><div class="stat-number">{t("num_crops", lang)}</div><div class="stat-label">{t("stat_crops", lang)}</div></div>
</div>
""", 1), unsafe_allow_html=True)

st.markdown('<hr class="divider">', unsafe_allow_html=True)

# The widget's own label stays fixed (so switching language keeps the uploaded photo);
# the translated label is shown just above it.
st.markdown(fx(f'<div class="upload-label">{t("uploader_lbl", lang)}</div>', 2), unsafe_allow_html=True)
uploaded_file = st.file_uploader("leaf photo", type=["jpg", "jpeg", "png"], key="leaf_photo", label_visibility="collapsed")

image = None
if uploaded_file:
    try:
        image = Image.open(uploaded_file).convert('RGB')
    except Exception:
        st.error(t("err_read_image", lang))

if not image:
    st.markdown(fx(f'<div class="placeholder-box"><div style="font-size:1.6rem;margin-bottom:0.4rem;">🌿</div><div class="placeholder-text">{t("placeholder", lang)}</div></div>', 2), unsafe_allow_html=True)
else:
    left, right = st.columns([1, 1], gap="large")

    with left:
        st.markdown(fx(f'<div class="glass-panel"><div class="panel-title">{t("preview_title", lang)}</div></div>', 2), unsafe_allow_html=True)
        st.image(image, use_container_width=True)

    with right:
        # The prediction is worked out once per photo and remembered,
        # so switching language later is instant (same numbers, new words).
        cache_id = getattr(uploaded_file, "file_id", None) or uploaded_file.name
        if ss.get("result_id") != cache_id:
            with st.spinner("🔬 " + t("analyzing", lang)):
                tensor = transform(image).unsqueeze(0)

                with torch.no_grad():
                    output = model(tensor)
                    probs = torch.softmax(output, 1)[0]
                    top3 = torch.topk(probs, 3)

                pred_idx = top3.indices[0].item()
                gradcam_img = generate_gradcam(model, tensor, pred_idx)

            ss.result_id = cache_id
            ss.result = {
                "pred": class_names[pred_idx],
                "conf": top3.values[0].item() * 100,
                "top3": [(class_names[top3.indices[i].item()], top3.values[i].item() * 100) for i in range(3)],
                "gradcam": gradcam_img,
            }
        res = ss.result
        pred, conf = res["pred"], res["conf"]
        translated_crop, translated_disease, healthy = i18n.describe(pred, lang)
        advice = i18n.treatment(pred, lang)

        if healthy:
            banner = (
                '<div class="healthy-banner">'
                f'<div class="banner-title">✅ {translated_crop} — {t("healthy_title", lang)}</div>'
                f'<div class="banner-sub">{t("healthy_sub", lang)}</div>'
                '</div>'
            )
        else:
            banner = (
                '<div class="disease-banner">'
                f'<div class="banner-title">⚠️ {translated_disease}</div>'
                f'<div class="banner-sub">({translated_crop})</div>'
                '</div>'
            )

        metrics = (
            '<div class="metric-row">'
            f'<div class="metric-card"><div class="metric-label">{t("crop_lbl", lang)}</div>'
            f'<div class="metric-value">{translated_crop}</div></div>'
            f'<div class="metric-card"><div class="metric-label">{t("conf_lbl", lang)}</div>'
            f'<div class="metric-value">{conf:.1f}%</div></div>'
            '</div>'
        )

        conf_bar = pbar(conf, 9)

        treatment = (
            '<div class="treatment-box">'
            f'<div class="treatment-title">{t("treatment_lbl", lang)}</div>'
            f'<div class="treatment-text">{advice}</div>'
            '</div>'
        )

        top3_rows = ''
        for cls, prob in res["top3"]:
            top3_rows += f'<span class="pred-label">{i18n.label(cls, lang)}: {prob:.1f}%</span>' + pbar(prob, 7)

        top3_block = (
            '<details style="margin-top:0.8rem;">'
            '<summary style="cursor:pointer;font-size:0.82rem;font-weight:700;color:#1e3a08;'
            'padding:0.5rem;background:rgba(140,190,100,0.30);border-radius:8px;list-style:none;">'
            f'{t("top3_lbl", lang)}</summary>'
            '<div style="padding:0.6rem 0.2rem 0.2rem;">' + top3_rows + '</div>'
            '</details>'
        )

        html = (
            '<div class="glass-panel">'
            f'<div class="panel-title">{t("analysis_title", lang)}</div>'
            + banner + metrics + conf_bar + treatment + top3_block +
            '</div>'
        )

        st.markdown(fx(html, 3), unsafe_allow_html=True)
        title_words = f"{translated_crop}, {t('healthy_title', lang)}" if healthy else f"{translated_disease}, {translated_crop}"
        speak_button(f"{title_words}. {t('conf_lbl', lang)[2:]}: {conf:.0f}%. {advice}", key="speak_result")

    # Grad-CAM section
    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(fx(f'<div class="glass-panel"><div class="panel-title">{t("gradcam_title", lang)}</div><div class="gradcam-note">{t("gradcam_desc", lang)}</div></div>', 4), unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1.2, 1, 1.2])
    with col2:
        st.image(res["gradcam"], use_container_width=True)

st.markdown('<hr class="divider">', unsafe_allow_html=True)
st.markdown(fx(f'<div class="section-label">{t("how_works", lang)}</div>', 5), unsafe_allow_html=True)

st.markdown(fx(f"""
<div class="steps-grid">
    <div class="step-card"><div class="step-number">{t("step1_num", lang)}</div><div class="step-title">{t("step1_t", lang)}</div><div class="step-desc">{t("step1_d", lang)}</div></div>
    <div class="step-card"><div class="step-number">{t("step2_num", lang)}</div><div class="step-title">{t("step2_t", lang)}</div><div class="step-desc">{t("step2_d", lang)}</div></div>
    <div class="step-card"><div class="step-number">{t("step3_num", lang)}</div><div class="step-title">{t("step3_t", lang)}</div><div class="step-desc">{t("step3_d", lang)}</div></div>
</div>
""", 6), unsafe_allow_html=True)

# Supported Crops Elements
pill_crops = [
    ("🍎", "Apple"), ("🌽", "Corn (maize)"), ("🍇", "Grape"), ("🥔", "Potato"), ("🍅", "Tomato"),
    ("🍑", "Peach"), ("🍒", "Cherry (including sour)"), ("🫐", "Blueberry"), ("🌶️", "Pepper, bell"),
    ("🍓", "Strawberry"), ("🌿", "Soybean"), ("🎃", "Squash"), ("🍊", "Orange"), ("🍇", "Raspberry")
]

crop_pills_html = ""
for emoji, c_key in pill_crops:
    crop_pills_html += f'<div class="crop-pill"><span class="crop-emoji">{emoji}</span>{i18n.crop_name(c_key, lang)}</div>'

st.markdown(fx(f'<div class="section-label">{t("supported_crops", lang)}</div>', 7), unsafe_allow_html=True)
st.markdown(fx(f'<div class="crops-grid">{crop_pills_html}</div>', 8), unsafe_allow_html=True)

st.markdown(fx(f"""
<div class="footer">
    {t("footer_text", lang)}
</div>
""", 9), unsafe_allow_html=True)
