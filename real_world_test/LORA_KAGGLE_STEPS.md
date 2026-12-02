# How to run the LoRA notebook on Kaggle

Notebook: `real_world_test/lora_plantdoc_kaggle.ipynb`

## What LoRA is, in one minute

Your ResNet-50 learned from clean lab photos (PlantVillage), so it gets confused by real farm photos.
LoRA is a cheap way to teach a big model something new:

- Take a big, already-trained vision model (ViT, about 86 million numbers inside).
- **Freeze** it. It does not change.
- Add small "adapter" pieces (LoRA) to its attention layers, plus a new last layer for our classes.
- Train **only those**: about 1–2% of the numbers. Training is fast on a free GPU, and the saved
  adapter is a few MB instead of hundreds of MB.

## Steps

1. **Upload your model to Kaggle (once).** kaggle.com → *Datasets* → *New Dataset* → drag in
   `best_model.pth` (the real ~94 MB file from this folder) → name it e.g. `krushi-guard-model` → *Create*.
   Keep it private.
2. **New notebook.** kaggle.com → *Code* → *New Notebook* → *File* → *Import Notebook* → choose
   `real_world_test/lora_plantdoc_kaggle.ipynb`.
3. **Turn on the GPU and internet.** Right panel → *Session options*:
   *Accelerator* = **GPU T4 x1** (or P100), *Internet* = **On**
   (Kaggle asks for phone verification the first time).
4. **Add the inputs.** Right panel → **+ Add Input**:
   - search **PlantDoc** and add a PlantDoc dataset (one that has `train` and `test` folders);
   - search your own **krushi-guard-model** dataset and add it.

   If no PlantDoc dataset is added, the notebook downloads the original from GitHub instead.
5. **Run All** (top menu). It takes about 20–30 minutes on a T4. Watch the training log: one line per epoch.
6. **Download the results.** Right panel → *Output* → `krushi_guard_lora_results.zip`. Inside:
   - `lora_results.md`: the before/after table and per-class F1;
   - `lora_confusion_matrix.png`;
   - `class_mapping.md`;
   - `krushi-guard-plantdoc-lora/`: the adapter (small files).
7. Send me `lora_results.md` (or put the zip's files into `real_world_test/`) and we decide together
   whether it is good enough to put in the app.

### If something goes wrong

| Message | What to do |
|---|---|
| `No GPU` | Step 3: choose GPU T4 x1, then Run All again. |
| `best_model.pth not found` | Step 4: add your model dataset. |
| `Git LFS pointer file` | You uploaded the small pointer file from GitHub. Upload the real ~94 MB file from your PC. |
| `CUDA out of memory` | In step 1 of the notebook set `MODEL_NAME = "facebook/deit-small-patch16-224"` or `BATCH_SIZE = 16`. |
| `pip install` / download errors | Internet must be **On** (step 3). |

### Optional: put the adapter on Hugging Face

1. huggingface.co → *Settings* → *Access Tokens* → create a token with **write** access.
2. Kaggle notebook → *Add-ons* → *Secrets* → add `HF_TOKEN` with that token, and switch it on.
3. In the notebook's step 1 set `UPLOAD_TO_HF = True` and run the last cell.
   It uploads to `pinglekhushboo/krushi-guard-plantdoc-lora`.

## How the comparison stays honest

- The **test set** (PlantDoc `test/`) is used **once**, at the end. Nothing is tuned on it.
- The best epoch is picked on a **hold-out from PlantDoc `train/`** (10% of each class).
- Train photos that are exact copies of test photos are **removed** first.
- The ResNet is scored two ways: on **all 38 classes** (how the app works today), and on **the same
  classes the LoRA model knows** (a fair, like-for-like comparison).
- `lora_results.md` says plainly whether LoRA is better, the same or worse.
- Remember the earlier **full fine-tune** of the ResNet reached **61.4%** on the same test set
  (`results.md`). LoRA should be compared with that too.
