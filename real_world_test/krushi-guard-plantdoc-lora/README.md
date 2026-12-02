---
library_name: peft
base_model: google/vit-base-patch16-224-in21k
license: cc-by-4.0
tags: [lora, image-classification, plant-disease, plantdoc]
---

# Krushi Guard: PlantDoc LoRA adapter

LoRA adapter (r=16, alpha=32, query/value) for `google/vit-base-patch16-224-in21k`, trained on real field photos from PlantDoc for 28 plant disease classes (PlantVillage class names).

PlantDoc test: accuracy 74.2%, macro-F1 0.725 (236 photos).

```python
import json, torch
from huggingface_hub import hf_hub_download
from transformers import AutoImageProcessor, AutoModelForImageClassification
from peft import PeftModel
repo = "pinglekhushboo/krushi-guard-plantdoc-lora"
m = json.load(open(hf_hub_download(repo, "label_mapping.json")))
id2label = {int(k): v for k, v in m["id2label"].items()}
base = AutoModelForImageClassification.from_pretrained(m["base_model"], num_labels=len(id2label), id2label=id2label,
    label2id=m["label2id"], ignore_mismatched_sizes=True)
model = PeftModel.from_pretrained(base, repo).eval()
processor = AutoImageProcessor.from_pretrained(repo)
```

Dataset: PlantDoc (Singh et al., 2020), CC BY 4.0. Not a replacement for advice from a local agriculture officer.