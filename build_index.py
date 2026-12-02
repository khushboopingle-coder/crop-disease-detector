"""Build the Kisan Mitra search index once: python build_index.py
(The app also rebuilds it by itself if the files in knowledge/ change.)"""
import time

import kisan_kb

t = time.time()
n = kisan_kb.build_index(show=True)
print(f"Indexed {n} documents in {time.time() - t:.0f} s -> {kisan_kb.INDEX}")
