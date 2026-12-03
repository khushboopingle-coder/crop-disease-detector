"""Build the Kisan Mitra search index once.

  python build_index.py            local multilingual model  -> knowledge/index.npz
  python build_index.py --gemini   Gemini embeddings (needs GEMINI_API_KEY in the environment or
                                   .streamlit/secrets.toml)  -> knowledge/index_gemini.npz
                                   Commit that file so the cloud app does not have to build it.
(The app also rebuilds an index by itself if the files in knowledge/ change.)"""
import os
import sys
import time

import kisan_kb

t = time.time()
if "--gemini" in sys.argv:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        import tomllib
        with open(".streamlit/secrets.toml", "rb") as f:
            key = tomllib.load(f).get("GEMINI_API_KEY")
    if not kisan_kb.build_gemini_index(key, log=lambda m: print(m, flush=True)):
        sys.exit("Not finished (free quota). Run the same command again later; it continues where it stopped.")
    print(f"Indexed {len(kisan_kb.documents())} documents in {time.time() - t:.0f} s -> {kisan_kb.GEMINI_INDEX}")
else:
    n = kisan_kb.build_index(show=True)
    print(f"Indexed {n} documents in {time.time() - t:.0f} s -> {kisan_kb.INDEX}")
