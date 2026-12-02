# Kisan Mitra knowledge base

The "Ask a question" assistant answers only from these files.

| File | What is in it |
|---|---|
| `disease_facts.json` | The 38 leaf-model classes: symptoms, cause, organic + chemical treatment (product type only, never a dose), prevention. Names and short advice in Hindi/Marathi come from `../translations.json`. |
| `crop_guide.json` | Soil types, pH, soil testing, NPK basics, manure and bio-fertilizers, seasons, safe spraying (IPM), Kisan Call Centre, and short notes for the 14 model crops plus Vidarbha crops (cotton, soybean, tur, gram, wheat, orange, chilli, onion, paddy). |
| `kcc_maharashtra.jsonl` | 3,134 cleaned Kisan Call Centre questions and answers from Maharashtra (mostly Vidarbha), 2009-2018. Made by `build_kcc.py` from the Hugging Face dataset `Vrushali/MH` (a mirror of the open KCC data on data.gov.in). |
| `banned_pesticides.json` | Pesticides banned or restricted in India. KCC rows naming them were removed, and answers that mention them are blocked. |
| `index.npz` | The search index (made by `python build_index.py`). |

KCC answers often name brands and exact doses. The assistant is told to use only the product type and to say "follow the dose on the label".
