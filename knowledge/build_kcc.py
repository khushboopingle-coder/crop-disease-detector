"""Make a small, clean Kisan Call Centre (KCC) subset for Krushi Guard's assistant.

Source: Maharashtra KCC query/answer logs 2009-2018, Hugging Face dataset "Vrushali/MH"
(a mirror of the open KCC data from data.gov.in, Government Open Data License - India).

Run once (the 135 MB download is NOT kept in the project):
    python knowledge/build_kcc.py <folder with the two parquet files>
Writes knowledge/kcc_maharashtra.jsonl (a few thousand good Q&A rows).

Cleaning:
- Vidarbha districts first, then the rest of Maharashtra
- only farming questions (plant protection, fertilizer, seeds, sowing, soil, water, weeds…),
  no weather / market / scheme calls
- Marathi answers stored as number codes (e.g. "23502367…") are turned back into letters
- very short or code-only answers are dropped, repeated questions are merged
- any row naming a pesticide banned (or restricted) in India is dropped (banned_pesticides.json)
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
VIDARBHA = {"BULDANA", "AKOLA", "WASHIM", "AMRAVATI", "YEVATMAL", "NAGPUR", "WARDHA",
            "CHANDRAPUR", "BHANDARA", "GONDIYA", "GADCHIROLI"}
# KCC crop name -> our crop name, and how many rows to keep
CROPS = {
    "Cotton Kapas": ("Cotton", 450), "Soybean bhat": ("Soybean", 350),
    "Pigeon pea red gramarhartur": ("Tur (pigeon pea)", 250),
    "Bengal Gram GramChick PeaKabuliChana": ("Gram (chickpea)", 220),
    "Wheat": ("Wheat", 160), "Orange": ("Orange", 220), "Tomato": ("Tomato", 220),
    "Chillies": ("Chilli", 200), "Onion": ("Onion", 160), "Potato": ("Potato", 130),
    "Grape": ("Grape", 170), "Maize Makka": ("Maize (corn)", 170), "Paddy Dhan": ("Paddy (rice)", 120),
    "Capsicum": ("Capsicum (bell pepper)", 120), "Bell Pepper": ("Capsicum (bell pepper)", 40),
    "Strawberry": ("Strawberry", 60), "Apple": ("Apple", 40), "Pumpkin": ("Pumpkin / squash", 60),
    "Bush Squash": ("Pumpkin / squash", 20), "Sweet Cherry": ("Cherry", 9), "Peach": ("Peach", 16),
}
TYPES = {"Plant Protection", "Fertilizer Use and Availability", "Nutrient Management", "Cultural Practices",
         "Field Preparation", "Varieties", "Seeds and Planting Material", "Seeds", "Weed Management",
         "Bio-Pesticides and Bio-Fertilizers", "Sowing Time and Weather", "Water Management",
         "Organic Farming", "Soil Testing", "Integrated Pest Management"}

BANNED = [w.lower() for w in json.loads((HERE / "banned_pesticides.json").read_text(encoding="utf-8"))["match_words"]]
CODE = re.compile(r"\d{8,}")


def decode(text):
    """'2350236723602366' -> 'मिरची' (Devanagari letters saved as 4-digit numbers)."""
    def one(m):
        s = m.group(0)
        if len(s) % 4:
            return s
        parts = [int(s[i:i + 4]) for i in range(0, len(s), 4)]
        if all(2304 <= p <= 2431 or p in (8204, 8205) for p in parts):
            return "".join(map(chr, parts))
        return s
    return CODE.sub(one, str(text))


def clean(text):
    text = decode(text)
    text = re.sub(r"\s+", " ", text).strip(" .,-")
    return text


def good(q, a):
    words = re.findall(r"[A-Za-zऀ-ॿ]{3,}", a)
    if len(a) < 40 or len(words) < 6:
        return False
    if len(re.findall(r"[A-Za-zऀ-ॿ]{3,}", q)) < 2:
        return False
    low = (q + " " + a).lower()
    return not any(b in low for b in BANNED)


def main(folder):
    files = sorted(Path(folder).glob("*.parquet"))
    cols = ["Crop", "QueryType", "QueryText", "KccAns", "DistrictName", "Year"]
    df = pd.concat([pd.read_parquet(f, columns=cols) for f in files])
    df = df[df.Crop.isin(CROPS) & df.QueryType.isin(TYPES)].copy()
    df["vid"] = df.DistrictName.str.upper().isin(VIDARBHA)
    df = df.sort_values(["vid", "Year"], ascending=[False, False])
    out, seen, count = [], set(), {}
    for r in df.itertuples():
        crop, cap = CROPS[r.Crop]
        if count.get(r.Crop, 0) >= cap:
            continue
        q, a = clean(r.QueryText), clean(r.KccAns)
        if not good(q, a):
            continue
        key = (crop, re.sub(r"[^a-zऀ-ॿ]", "", q.lower())[:60])
        if key in seen:
            continue
        seen.add(key)
        count[r.Crop] = count.get(r.Crop, 0) + 1
        out.append({"id": f"kcc-{len(out) + 1:05d}", "crop": crop, "type": r.QueryType,
                    "district": str(r.DistrictName).title(), "year": int(r.Year), "q": q, "a": a})
    path = HERE / "kcc_maharashtra.jsonl"
    with open(path, "w", encoding="utf-8") as f:
        for row in out:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"{len(out)} rows -> {path}")
    print({CROPS[k][0]: v for k, v in count.items()})


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
