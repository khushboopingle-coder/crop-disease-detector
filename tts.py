"""Server voice for the 🔊 buttons (used only when the browser has no voice for the language).

edge-tts (Microsoft neural voices) first, gTTS (Google) as a backup. Each MP3 is saved in
.tts_cache/ under a name made from the language + text, so the same sentence is never made twice.
Both services need internet: the spoken text is sent to Microsoft or Google to make the audio.
"""
import asyncio
import base64
import hashlib
from pathlib import Path

VOICES = {"en": "en-IN-NeerjaNeural", "hi": "hi-IN-SwaraNeural", "mr": "mr-IN-AarohiNeural"}
GTTS = {"en": dict(lang="en", tld="co.in"), "hi": dict(lang="hi"), "mr": dict(lang="mr")}
CACHE = Path(__file__).parent / ".tts_cache"
MAX_CHARS = 1500


def _edge(text, lang, path):
    import edge_tts
    asyncio.run(edge_tts.Communicate(text, VOICES[lang]).save(str(path)))


def _gtts(text, lang, path):
    from gtts import gTTS
    gTTS(text, **GTTS[lang]).save(str(path))


def mp3(text, lang):
    """MP3 bytes of `text` read in `lang`, or None if no voice service could be reached."""
    text = " ".join(str(text).split())[:MAX_CHARS]
    if not text or lang not in VOICES:
        return None
    CACHE.mkdir(exist_ok=True)
    path = CACHE / (hashlib.sha1(f"{lang}|{text}".encode("utf-8")).hexdigest() + ".mp3")
    if path.exists() and path.stat().st_size > 0:
        return path.read_bytes()
    for make in (_edge, _gtts):
        tmp = path.with_suffix(".part")
        try:
            make(text, lang, tmp)
            if tmp.exists() and tmp.stat().st_size > 0:
                tmp.replace(path)
                return path.read_bytes()
        except Exception:
            pass
        finally:
            tmp.unlink(missing_ok=True)
    return None


def mp3_b64(text, lang):
    data = mp3(text, lang)
    return base64.b64encode(data).decode() if data else None
