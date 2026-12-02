# LoRA fine-tuning on PlantDoc (real field photos)

**Result:** LoRA-ViT is **better** on these field photos: +45.8% accuracy.

Test set: PlantDoc `test/`, 236 photos in 27 classes. It was used **once**, after training. The best epoch was chosen on a hold-out from PlantDoc `train/` (234 photos). 11 train photos that were exact copies of test photos were removed.

LoRA-ViT: `google/vit-base-patch16-224-in21k`, LoRA r=16, alpha=32, dropout=0.1 on attention query/value, classifier head trained; 15 epochs, batch 32, lr 0.002, field-photo augmentation; trained on 2097 PlantDoc train photos.

## Before vs after

| | ResNet-50 (before, `best_model.pth`) | LoRA-ViT (after) |
|---|---|---|
| Accuracy, PlantDoc test | 28.4% (all 38 classes) / 30.1% (same 28 classes) | **74.2%** |
| Macro-F1 | 0.242 / 0.256 | **0.725** |
| Training time | not part of this run (trained earlier on PlantVillage) | 9.4 min on Tesla T4 |
| Trainable parameters | 24,576,614 (all, 100%) | 611,356 of 86,431,544 (0.71%) |
| Model file size | 94 MB | adapter 2.3 MB (+ base ViT download, about 330 MB) |

*All 38 classes* = how the app works today. *Same classes* = the ResNet may only choose among the 28 classes the LoRA model knows, which is the fairest comparison. The LoRA model cannot predict the 10 PlantVillage classes that have no PlantDoc photos.

## Per-class F1 (ResNet-50: all 38 classes)

| Class | Test images | ResNet-50 F1 | LoRA-ViT F1 |
|---|---|---|---|
| `Apple___Apple_scab` | 10 | 0.27 | 0.80 |
| `Apple___Cedar_apple_rust` | 10 | 0.00 | 0.80 |
| `Apple___healthy` | 9 | 0.40 | 0.78 |
| `Blueberry___healthy` | 11 | 0.48 | 0.76 |
| `Cherry_(including_sour)___healthy` | 10 | 0.00 | 0.78 |
| `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot` | 4 | 0.24 | 0.20 |
| `Corn_(maize)___Common_rust_` | 10 | 0.00 | 1.00 |
| `Corn_(maize)___Northern_Leaf_Blight` | 12 | 0.27 | 0.61 |
| `Grape___Black_rot` | 8 | 0.18 | 1.00 |
| `Grape___healthy` | 12 | 0.67 | 0.96 |
| `Peach___healthy` | 9 | 0.46 | 0.94 |
| `Pepper,_bell___Bacterial_spot` | 9 | 0.24 | 0.72 |
| `Pepper,_bell___healthy` | 8 | 0.48 | 0.59 |
| `Potato___Early_blight` | 8 | 0.40 | 0.33 |
| `Potato___Late_blight` | 8 | 0.00 | 0.53 |
| `Raspberry___healthy` | 7 | 0.52 | 0.88 |
| `Soybean___healthy` | 8 | 0.31 | 0.77 |
| `Squash___Powdery_mildew` | 6 | 0.50 | 1.00 |
| `Strawberry___healthy` | 8 | 0.00 | 1.00 |
| `Tomato___Bacterial_spot` | 9 | 0.00 | 0.33 |
| `Tomato___Early_blight` | 9 | 0.42 | 0.52 |
| `Tomato___Late_blight` | 10 | 0.25 | 0.73 |
| `Tomato___Leaf_Mold` | 6 | 0.00 | 0.36 |
| `Tomato___Septoria_leaf_spot` | 11 | 0.27 | 0.87 |
| `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | 6 | 0.00 | 0.91 |
| `Tomato___Tomato_mosaic_virus` | 10 | 0.00 | 0.78 |
| `Tomato___healthy` | 8 | 0.18 | 0.62 |

![Confusion matrices](lora_confusion_matrix.png)

## Training history (validation = PlantDoc train hold-out, not test)

| Epoch | Train loss | Val accuracy | Val macro-F1 |
|---|---|---|---|
| 1 | 2.865 | 55.6% | 0.424 |
| 2 | 1.625 | 68.8% | 0.606 |
| 3 | 1.353 | 71.8% | 0.660 |
| 4 | 1.229 | 74.8% | 0.691 |
| 5 | 1.154 | 72.6% | 0.667 |
| 6 | 1.072 | 71.8% | 0.679 |
| 7 | 1.040 | 75.2% | 0.706 |
| 8 (best) | 0.973 | 76.5% | 0.707 |
| 9 | 0.912 | 74.4% | 0.681 |
| 10 | 0.883 | 76.1% | 0.701 |
| 11 | 0.852 | 76.5% | 0.699 |
| 12 | 0.827 | 74.8% | 0.687 |
| 13 | 0.798 | 75.6% | 0.694 |
| 14 | 0.795 | 75.2% | 0.685 |
| 15 | 0.793 | 74.8% | 0.688 |

## PlantDoc → PlantVillage class mapping

| PlantDoc folder | PlantVillage class (app) | train images | test images |
|---|---|---|---|
| Apple leaf | `Apple___healthy` | 82 | 9 |
| Apple rust leaf | `Apple___Cedar_apple_rust` | 79 | 10 |
| Apple Scab Leaf | `Apple___Apple_scab` | 83 | 10 |
| Bell_pepper leaf | `Pepper,_bell___healthy` | 53 | 8 |
| Bell_pepper leaf spot | `Pepper,_bell___Bacterial_spot` | 62 | 9 |
| Blueberry leaf | `Blueberry___healthy` | 106 | 11 |
| Cherry leaf | `Cherry_(including_sour)___healthy` | 47 | 10 |
| Corn Gray leaf spot | `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot` | 64 | 4 |
| Corn leaf blight | `Corn_(maize)___Northern_Leaf_Blight` | 180 | 12 |
| Corn rust leaf | `Corn_(maize)___Common_rust_` | 106 | 10 |
| grape leaf | `Grape___healthy` | 57 | 12 |
| grape leaf black rot | `Grape___Black_rot` | 56 | 8 |
| Peach leaf | `Peach___healthy` | 103 | 9 |
| Potato leaf early blight | `Potato___Early_blight` | 109 | 8 |
| Potato leaf late blight | `Potato___Late_blight` | 97 | 8 |
| Raspberry leaf | `Raspberry___healthy` | 112 | 7 |
| Soyabean leaf | `Soybean___healthy` | 57 | 8 |
| Squash Powdery mildew leaf | `Squash___Powdery_mildew` | 124 | 6 |
| Strawberry leaf | `Strawberry___healthy` | 88 | 8 |
| Tomato Early blight leaf | `Tomato___Early_blight` | 79 | 9 |
| Tomato leaf | `Tomato___healthy` | 55 | 8 |
| Tomato leaf bacterial spot | `Tomato___Bacterial_spot` | 101 | 9 |
| Tomato leaf late blight | `Tomato___Late_blight` | 101 | 10 |
| Tomato leaf mosaic virus | `Tomato___Tomato_mosaic_virus` | 44 | 10 |
| Tomato leaf yellow virus | `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | 70 | 6 |
| Tomato mold leaf | `Tomato___Leaf_Mold` | 85 | 6 |
| Tomato Septoria leaf spot | `Tomato___Septoria_leaf_spot` | 140 | 11 |
| Tomato two spotted spider mites leaf | `Tomato___Spider_mites Two-spotted_spider_mite` | 2 | 0 |

**PlantDoc folders with no PlantVillage match** (not used): none

**PlantVillage classes with no PlantDoc photos** (10; the LoRA model cannot predict these, the ResNet can): `Apple___Black_rot`, `Cherry_(including_sour)___Powdery_mildew`, `Corn_(maize)___healthy`, `Grape___Esca_(Black_Measles)`, `Grape___Leaf_blight_(Isariopsis_Leaf_Spot)`, `Orange___Haunglongbing_(Citrus_greening)`, `Peach___Bacterial_spot`, `Potato___healthy`, `Strawberry___Leaf_scorch`, `Tomato___Target_Spot`


## Notes

- The PlantDoc test set is small (a few to ~12 photos per class), so per-class numbers jump around a lot; a difference of 1-2 photos changes a class F1 a lot.
- PlantDoc photos come from the web and have some label noise.
- Earlier, a *full* fine-tune of the ResNet-50 on PlantDoc reached 61.4% top-1 on the same test set (see `results.md`); compare with that too, not only with the original ResNet.
