"""Question embeddings from the Hugging Face Inference API: meaning search without a model in memory.

The knowledge base is embedded ONCE on a PC (python build_index.py) with the same model and saved
in knowledge/index.npz. At question time only the question is sent to Hugging Face.
HF_TOKEN needs the permission "Make calls to Inference Providers".
"""
import numpy as np
import requests

URL = "https://router.huggingface.co/hf-inference/models/{}/pipeline/feature-extraction"


def embed(texts, model, token, timeout=5):
    """Unit-length vectors, one row per text. Raises on any problem."""
    r = requests.post(URL.format(model), json={"inputs": [t[:2000] for t in texts]},
                      headers={"Authorization": f"Bearer {token}"}, timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"Hugging Face {r.status_code}: {r.text[:200]}")
    v = np.array(r.json(), dtype=np.float32)
    if v.ndim != 2 or len(v) != len(texts):
        raise RuntimeError(f"Hugging Face: unexpected answer shape {v.shape}")
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
