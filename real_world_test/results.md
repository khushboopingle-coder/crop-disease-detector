# Real-world test: PlantDoc field images

Model: `best_model.pth` (ResNet-50, trained on PlantVillage, 38 classes), same preprocessing as `app.py`.
Data: [PlantDoc](https://github.com/pratikkayal/PlantDoc-Dataset) `test/` split - real photos of leaves
in fields and gardens, with cluttered backgrounds, varied lighting and often several leaves per image.
All 27 PlantDoc test classes that have a PlantVillage equivalent were used.
The model predicts over all 38 classes, exactly as in the app.

| Metric | Value |
|---|---|
| Images evaluated | 236 |
| Top-1 accuracy | **28.4%** |
| Top-3 accuracy | 55.1% |
| Correct crop (any disease) | 57.6% |
| PlantVillage validation accuracy (for comparison) | 99.57% |

## Per-class accuracy

| PlantDoc class | Mapped PlantVillage class | Images | Top-1 correct | Top-1 acc | Top-3 acc |
|---|---|---|---|---|---|
| Apple Scab Leaf | `Apple___Apple_scab` | 10 | 2 | 20% | 40% |
| Apple leaf | `Apple___healthy` | 9 | 3 | 33% | 44% |
| Apple rust leaf | `Apple___Cedar_apple_rust` | 10 | 0 | 0% | 50% |
| Bell_pepper leaf spot | `Pepper,_bell___Bacterial_spot` | 9 | 3 | 33% | 78% |
| Bell_pepper leaf | `Pepper,_bell___healthy` | 8 | 5 | 62% | 88% |
| Blueberry leaf | `Blueberry___healthy` | 11 | 5 | 45% | 55% |
| Cherry leaf | `Cherry_(including_sour)___healthy` | 10 | 0 | 0% | 0% |
| Corn Gray leaf spot | `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot` | 4 | 3 | 75% | 100% |
| Corn leaf blight | `Corn_(maize)___Northern_Leaf_Blight` | 12 | 3 | 25% | 100% |
| Corn rust leaf | `Corn_(maize)___Common_rust_` | 10 | 0 | 0% | 20% |
| Peach leaf | `Peach___healthy` | 9 | 3 | 33% | 56% |
| Potato leaf early blight | `Potato___Early_blight` | 8 | 4 | 50% | 62% |
| Potato leaf late blight | `Potato___Late_blight` | 8 | 0 | 0% | 38% |
| Raspberry leaf | `Raspberry___healthy` | 7 | 6 | 86% | 100% |
| Soyabean leaf | `Soybean___healthy` | 8 | 2 | 25% | 62% |
| Squash Powdery mildew leaf | `Squash___Powdery_mildew` | 6 | 2 | 33% | 50% |
| Strawberry leaf | `Strawberry___healthy` | 8 | 0 | 0% | 25% |
| Tomato Early blight leaf | `Tomato___Early_blight` | 9 | 8 | 89% | 100% |
| Tomato Septoria leaf spot | `Tomato___Septoria_leaf_spot` | 11 | 2 | 18% | 73% |
| Tomato leaf bacterial spot | `Tomato___Bacterial_spot` | 9 | 0 | 0% | 11% |
| Tomato leaf late blight | `Tomato___Late_blight` | 10 | 3 | 30% | 80% |
| Tomato leaf mosaic virus | `Tomato___Tomato_mosaic_virus` | 10 | 0 | 0% | 20% |
| Tomato leaf yellow virus | `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | 6 | 0 | 0% | 33% |
| Tomato leaf | `Tomato___healthy` | 8 | 1 | 12% | 12% |
| Tomato mold leaf | `Tomato___Leaf_Mold` | 6 | 0 | 0% | 33% |
| grape leaf black rot | `Grape___Black_rot` | 8 | 1 | 12% | 62% |
| grape leaf | `Grape___healthy` | 12 | 11 | 92% | 92% |

## Most frequent predictions

- `Tomato___Early_blight`: 29 of 236 images (12%)
- `Grape___healthy`: 21 of 236 images (9%)
- `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot`: 21 of 236 images (9%)
- `Raspberry___healthy`: 16 of 236 images (7%)
- `Pepper,_bell___Bacterial_spot`: 16 of 236 images (7%)

![Confusion matrix](confusion_matrix.png)

## Notes

- The PlantDoc test split is small (4-12 images per class), so per-class numbers are noisy.
- PlantDoc's plain "<crop> leaf" classes are mapped to the PlantVillage `healthy` class.
- PlantDoc images were collected from the web and contain some label noise.
- Images that could not be opened: 0.

Reproduce: `python real_world_test/evaluate_plantdoc.py <PlantDoc-Dataset>/test`
