"""Build the Kisan Mitra search index once, on a PC:  python build_index.py

Embeds every document with the multilingual model (needs "pip install sentence-transformers")
and saves knowledge/index.npz. Commit that file. Run again after changing files in knowledge/."""
import time

import kisan_kb

t = time.time()
n = kisan_kb.build_index(show=True)
print(f"Indexed {n} documents in {time.time() - t:.0f} s -> {kisan_kb.INDEX}")
