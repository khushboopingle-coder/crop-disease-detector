# 🌿 Krushi Guard — Crop Disease Detector

<p align="center">
  <img src="https://img.shields.io/badge/Accuracy-99.57%25-brightgreen?style=for-the-badge&logo=checkmarx" />
  <img src="https://img.shields.io/badge/Model-ResNet--50-blue?style=for-the-badge&logo=pytorch" />
  <img src="https://img.shields.io/badge/Classes-38%20Diseases-green?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Built%20with-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit" />
  <img src="https://img.shields.io/badge/For-Indian%20Farmers%20🇮🇳-orange?style=for-the-badge" />
</p>

<p align="center">
  <b>Instant AI-powered crop disease detection — upload a leaf photo, get a diagnosis and treatment plan in seconds.</b>
</p>

---

## 🚀 Live Demo

<p align="center">
  <a href="https://crop-disease-detector-ai.streamlit.app/">
    <img src="https://img.shields.io/badge/🌿%20Try%20Krushi%20Guard%20Live-Click%20Here-brightgreen?style=for-the-badge" />
  </a>
</p>

👉 **[https://crop-disease-detector-ai.streamlit.app/](https://crop-disease-detector-ai.streamlit.app/)**

> No installation needed — just open the link and upload a leaf photo!

---

## 📖 How to Use

| Step | What to Do |
|------|-----------|
| 1️⃣ | Open the live link above |
| 2️⃣ | Click **Browse files** or drag and drop a leaf photo (JPG or PNG) |
| 3️⃣ | Wait 1-2 seconds for the AI to analyse |
| 4️⃣ | See the detected disease name and confidence score |
| 5️⃣ | Read the treatment advice and act immediately |

> 💡 **Tip** — Use a clear, close-up photo of a single leaf in good natural lighting for best results!

---

## ✨ Features

| Feature | Details |
|--------|---------|
| 🎯 Accuracy | 99.57% on PlantVillage dataset |
| 🌾 Disease Classes | 38 classes across 14 crop types |
| 💊 Treatment Advice | Actionable treatment for every disease |
| 📊 Top 3 Predictions | With confidence scores |
| ⚡ Speed | Results in under 2 seconds |
| 🇮🇳 Farmer Focused | Kisan helpline number included |

---

## 🌱 Supported Crops (14 Types)

| | | | | |
|--|--|--|--|--|
| 🍎 Apple | 🌽 Corn | 🍇 Grape | 🥔 Potato | 🍅 Tomato |
| 🍑 Peach | 🍒 Cherry | 🫐 Blueberry | 🌶️ Pepper | 🍓 Strawberry |
| 🌿 Soybean | 🎃 Squash | 🍊 Orange | 🍇 Raspberry | |

---

## 🧠 Model & Training

| Detail | Info |
|--------|------|
| Architecture | ResNet-50 (Transfer Learning) |
| Dataset | PlantVillage (87,000+ images) |
| Training Platform | Google Colab (T4 GPU) |
| Epochs | 10 |
| Best Val Accuracy | 99.57% |
| Framework | PyTorch |
| Optimizer | Adam |

### Training Progress

| Epoch | Train Loss | Train Acc | Val Acc |
|-------|-----------|-----------|---------|
| 1 | 0.847 | 74.23% | 89.12% |
| 5 | 0.142 | 95.80% | 98.21% |
| 10 | 0.068 | 97.87% | **99.57%** |

---

## 🌾 Real-world test

The 99.57% above is measured on PlantVillage: lab photos of single leaves on plain backgrounds.
To check real field photos, the model was tested on the
[PlantDoc](https://github.com/pratikkayal/PlantDoc-Dataset) **test split** (236 images, 27 classes that also
exist in PlantVillage; leaves photographed in fields and gardens). It was then fine-tuned on PlantDoc's
**train split only** (plus a sample of PlantVillage images); the test images were never used for training
or for picking the best epoch.

| PlantDoc test (236 images) | Original model | After fine-tuning |
|----------------------------|----------------|-------------------|
| Top-1 accuracy | 28.4% | **61.4%** |
| Top-3 accuracy | 55.1% | **89.4%** |

The fine-tuned weights (`best_model_plantdoc.pth`) are not in this repo; the app still loads `best_model.pth`.
The test set is small (4–12 images per class), so per-class numbers are noisy.

Full results: [real_world_test/results_finetuned.md](real_world_test/results_finetuned.md) ·
before vs after: [real_world_test/results.md](real_world_test/results.md)

### LoRA on field photos

A second approach: a Vision Transformer (`google/vit-base-patch16-224-in21k`) is kept **frozen**, and only
small LoRA adapters (r=16, alpha=32, on the attention query/value layers) plus a new classifier head are
trained on PlantDoc's train split, with field-photo augmentation (crops, flips, colour, blur). That is
**0.71%** of the model's weights (611k of 86M), trained in **9.4 minutes** on a free Kaggle T4 GPU.
Same honesty rules: train photos that were copies of test photos were removed, the best epoch was chosen on a
hold-out from the train split, and the test split was used once, at the end.

| PlantDoc test (236 images, 27 classes) | ResNet-50 (original) | ResNet-50 (full fine-tune) | LoRA-ViT |
|---|---|---|---|
| Top-1 accuracy | 28.4% | 61.4% | **74.2%** |
| Macro-F1 | 0.242 | — | **0.725** |
| Weights trained | 24.6M (all) | 24.6M (all) | 0.61M (0.71%) |
| File to ship | 94 MB | 94 MB | 2.3 MB adapter + 330 MB base ViT (downloaded once) |

Caveats: the LoRA model knows only the **28 classes that PlantDoc has**. It cannot predict the other 10
PlantVillage classes (e.g. orange greening, grape Esca), which the ResNet still covers. A few classes stay weak
(e.g. corn gray leaf spot, potato early blight, tomato bacterial spot: F1 ≤ 0.33), and with 4–12 test photos per
class, per-class numbers are noisy. The app uses it in **Field photo mode** (on by default); normal mode uses the ResNet.

Full results, per-class F1 and confusion matrices: [real_world_test/lora_results.md](real_world_test/lora_results.md) ·
notebook: [real_world_test/lora_plantdoc_kaggle.ipynb](real_world_test/lora_plantdoc_kaggle.ipynb) ·
adapter: [real_world_test/krushi-guard-plantdoc-lora/](real_world_test/krushi-guard-plantdoc-lora/)

---

## 📁 Project Structure

```
crop-disease-detector/
│
├── app.py                        # Streamlit web app
├── class_names.json              # 38 disease class labels
├── requirements.txt              # Python dependencies
├── Crop_Disease_Detector.ipynb   # Training notebook (Google Colab)
├── bg.jpg                        # Background image
├── real_world_test/              # PlantDoc field-image evaluation (script, results, confusion matrix)
└── best_model.pth                # Trained weights (download below)
```

---

## 📥 Download Model Weights

`best_model.pth` is not stored in this repo due to file size.

👉 **[Download best_model.pth from Google Drive](YOUR_GOOGLE_DRIVE_LINK)**

---

## 🔬 How It Works

```
📸 Upload leaf photo
        ↓
🔄 ResNet-50 processes image (224x224)
        ↓
📊 Softmax gives confidence scores for 38 classes
        ↓
💊 Top prediction + treatment advice displayed
```

---

## 📞 Farmer Support

**Kisan Call Centre: 1800-180-1551** — Free, 24/7 🇮🇳

---

## 👩‍💻 About

Built by **Khushboo Pingle** as part of an AI/ML project.
Trained on the PlantVillage dataset using ResNet-50 with PyTorch on Google Colab T4 GPU.

⭐ *Star this repo if it helped you!*