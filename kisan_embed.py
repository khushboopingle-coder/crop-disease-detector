"""Gemini embeddings: meaning-based search without keeping any model in memory.

The knowledge base is embedded ONCE (python build_index.py --gemini) and saved in
knowledge/index_gemini.npz, which is committed. At question time only the question is sent.
"""
import re
import time

import numpy as np
import requests

MODEL = "gemini-embedding-2"
DIM = 768
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:batchEmbedContents"


class EmbedError(Exception):
    def __init__(self, status, message, wait=None):
        super().__init__(f"{status}: {message[:200]}")
        self.status, self.message, self.wait = status, message, wait


def embed(texts, task, key, timeout=5):
    """Unit-length vectors (one row per text). task: "query" or "document".
    This model takes the task as words in front of the text (not as a setting)."""
    if task == "query":
        texts = ["task: search result | query: " + t for t in texts]
    body = {"requests": [{"model": "models/" + MODEL, "content": {"parts": [{"text": t[:2000]}]},
                          "outputDimensionality": DIM} for t in texts]}
    try:
        r = requests.post(URL.format(MODEL), json=body, headers={"x-goog-api-key": key}, timeout=timeout)
    except requests.RequestException as e:
        raise EmbedError("network", type(e).__name__)
    if r.status_code != 200:
        wait = re.search(r'"retryDelay":\s*"(\d+)', r.text)
        raise EmbedError(r.status_code, r.text, int(wait.group(1)) if wait else None)
    v = np.array([e["values"] for e in r.json()["embeddings"]], dtype=np.float32)
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def build(docs, fingerprint, path, key, batch=50, log=print):
    """Embeds every document and saves the index. Progress is kept in <path>.part.npz, so a run
    stopped by the free quota continues where it left off next time."""
    part = path.with_name(path.stem + ".part.npz")
    done = np.zeros((0, DIM), dtype=np.float16)
    if part.exists():
        z = np.load(part)
        if str(z["fp"]) == fingerprint:
            done = z["vecs"]
    fails = 0
    while len(done) < len(docs):
        texts = [f"title: {d['title']} | text: {d['text']}" for d in docs[len(done):len(done) + batch]]
        try:
            vecs = embed(texts, "document", key, timeout=60)
        except EmbedError as e:
            fails += 1
            daily = "PerDay" in e.message
            if daily or fails > 8:
                log(f"stopped at {len(done)}/{len(docs)}: {'daily quota used up' if daily else e}")
                return False
            time.sleep((e.wait or 30) + 2)
            continue
        fails = 0
        done = np.vstack([done, vecs.astype(np.float16)])
        np.savez(part, vecs=done, fp=np.array(fingerprint))
        log(f"{len(done)}/{len(docs)}")
    np.savez_compressed(path, vecs=done, ids=np.array([d["id"] for d in docs]), fp=np.array(fingerprint),
                        model=np.array(MODEL))
    part.unlink(missing_ok=True)
    return True
