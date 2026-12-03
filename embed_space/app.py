"""Krushi Guard Embed: turns texts into vectors for the app's meaning search.

One API endpoint, /embed: a list of texts in, one unit-length vector per text out.
Same model as the app's saved index (knowledge/index.npz), so the two can be compared.
"""
import spaces                      # ZeroGPU: must be imported before torch
import gradio as gr
import torch
from sentence_transformers import SentenceTransformer

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"     # cpu only when testing on a PC
model = SentenceTransformer("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device=DEVICE)


@spaces.GPU(duration=15)           # a GPU is lent to us only while this runs
def embed(texts):
    if not isinstance(texts, list) or not 0 < len(texts) <= 32:
        raise gr.Error("send a list of 1 to 32 texts")
    vecs = model.encode([str(t)[:2000] for t in texts], normalize_embeddings=True, device=DEVICE)
    return [[round(float(x), 6) for x in v] for v in vecs]


demo = gr.Interface(embed, gr.JSON(label='Texts, e.g. ["How to test soil?"]'), gr.JSON(label="Vectors"),
                    title="Krushi Guard Embed", api_name="embed", flagging_mode="never")

if __name__ == "__main__":
    demo.launch(ssr_mode=False)      # SSR (the Node proxy) stopped the Space right after starting
