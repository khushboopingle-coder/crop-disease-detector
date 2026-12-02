"""Tiny translation helper for Krushi Guard.

Every text lives in translations.json. Use t("login_title", "hi") to get a text.
If a text is missing in a language, the English one is shown instead.
"""
import json
from functools import lru_cache
from pathlib import Path

DEFAULT = "en"


@lru_cache(maxsize=1)
def data():
    with open(Path(__file__).with_name("translations.json"), encoding="utf-8") as f:
        return json.load(f)


def languages():
    """{"en": {"name": "English", "short": "EN", "speech": "en-IN"}, ...}"""
    return data()["languages"]


def _get(section, key, lang):
    d = data()
    return d.get(lang, {}).get(section, {}).get(key) or d[DEFAULT][section].get(key)


def t(key, lang, **fmt):
    text = _get("ui", key, lang) or key
    return text.format(**fmt) if fmt else text


def ui_table():
    """All UI texts for every language (sent to the 3D farm iframe)."""
    return {code: data()[code]["ui"] for code in languages()}


def _split(class_name):
    """'Corn_(maize)___Common_rust_' -> ('Corn (maize)', 'Common rust')"""
    parts = class_name.split("___")
    crop = parts[0].replace("_", " ").strip()
    disease = parts[1].replace("_", " ").strip() if len(parts) > 1 else "healthy"
    if "Corn" in crop:
        crop = "Corn (maize)"
    elif "Pepper" in crop:
        crop = "Pepper, bell"
    elif "Cherry" in crop:
        crop = "Cherry (including sour)"
    return crop, disease


def crop_name(crop_key, lang):
    return _get("crops", crop_key, lang) or crop_key


def describe(class_name, lang):
    """Returns (crop, disease, healthy) in the chosen language."""
    crop, disease = _split(class_name)
    healthy = "healthy" in class_name.lower()
    return crop_name(crop, lang), (_get("diseases", disease, lang) or disease), healthy


def label(class_name, lang):
    crop, disease, healthy = describe(class_name, lang)
    return f"{crop} — {t('healthy_title', lang) if healthy else disease}"


def treatment(class_name, lang):
    return _get("treatments", class_name, lang) or t("fallback_advice", lang)
