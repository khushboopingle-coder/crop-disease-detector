"""Question embeddings from our own Hugging Face Space (embed_space/): meaning search without a
model in the app's memory.

The knowledge base is embedded ONCE on a PC (python build_index.py) with the same model and saved
in knowledge/index.npz. At question time only the question is sent to the Space.
"""
from concurrent.futures import ThreadPoolExecutor

import numpy as np

_pool = ThreadPoolExecutor(4)      # lets us stop waiting even if the connection itself hangs
_clients = {}


def _call(texts, space, token):
    from gradio_client import Client
    if space not in _clients:
        _clients[space] = Client(space, token=token, verbose=False, httpx_kwargs={"timeout": 30})
    return _clients[space].predict(texts, api_name="/embed")


def embed(texts, space, token=None, timeout=8):
    """Unit-length vectors, one row per text. space: "user/space-name" or a URL.
    token: your HF_TOKEN, so ZeroGPU time counts against your own quota (not the small anonymous one).
    Raises if the Space fails, is asleep or is still waking up."""
    try:
        out = _pool.submit(_call, [t[:2000] for t in texts], space, token).result(timeout)
    except TimeoutError:
        raise RuntimeError(f"Space did not answer in {timeout} s (asleep or busy?)")
    except Exception:
        _clients.pop(space, None)      # connect afresh next time
        raise
    v = np.array(out, dtype=np.float32)
    if v.ndim != 2 or len(v) != len(texts):
        raise RuntimeError(f"Space: unexpected answer shape {v.shape}")
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
