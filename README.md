# 🌿 CropGuard AI — Crop Disease Detector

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
    <img src="https://img.shields.io/badge/🌿%20Try%20CropGuard%20AI%20Live-Click%20Here-brightgreen?style=for-the-badge" />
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
To see how the model does on real field photos, it was tested on the
[PlantDoc](https://github.com/pratikkayal/PlantDoc-Dataset) test split (leaves photographed in fields and
gardens, with cluttered backgrounds and varied lighting). All 27 PlantDoc test classes that also exist in
PlantVillage were mapped to their PlantVillage names; no retraining was done.

| Metric | PlantVillage (validation) | PlantDoc (real field photos) |
|--------|---------------------------|------------------------------|
| Images | — | 236 |
| Top-1 accuracy | 99.57% | **28.4%** |
| Top-3 accuracy | — | 55.1% |
| Correct crop (any disease) | — | 57.6% |

**Honest takeaway:** the model works very well on clean, PlantVillage-style photos, but on real field photos it
gets the exact disease right only about 1 time in 4, and the correct answer is in its top 3 about half the time.
It does best on Grape healthy (11/12), Tomato Early blight (8/9) and Raspberry healthy (6/7), and gets 0% on
several classes such as Cherry healthy, Corn Common rust, Tomato Bacterial spot and Tomato mosaic virus. It
over-predicts a few classes (e.g. *Tomato Early blight* for many tomato diseases). Treat the app's predictions on
field photos as a hint, not a diagnosis — training on field images (e.g. PlantDoc's train split) would be the next
step to close this gap.

Full per-class results and the confusion matrix: [real_world_test/results.md](real_world_test/results.md).
The test set is small (4–12 images per class), so per-class numbers are noisy.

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