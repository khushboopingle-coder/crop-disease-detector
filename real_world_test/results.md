# Real-world test: PlantDoc field images

Model: `best_model.pth` (ResNet-50, 38 PlantVillage classes), same preprocessing as `app.py`.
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

## Before vs after fine-tuning

`best_model_plantdoc.pth`: `best_model.pth` fine-tuned for 10 epochs on PlantDoc `train/` (2097 images, after removing 11 exact copies of test images) plus 2280 PlantVillage images (60 per class). Best epoch picked on a PlantDoc train hold-out (234 images); the test set was not used for training or selection.

| Metric | Before (`best_model.pth`) | After (`best_model_plantdoc.pth`) |
|---|---|---|
| PlantDoc test images | 236 | 236 |
| PlantDoc test top-1 | 28.4% | **61.4%** |
| PlantDoc test top-3 | 55.1% | 89.4% |
| PlantDoc test correct crop | 57.6% | 79.7% |
| PlantVillage held-out (1900 images) | 99.6% | 98.7% |

PlantVillage held-out: images from the public PlantVillage repo not used in this fine-tuning. The original training split is not known, so some of these images may have been in `best_model.pth`'s original training data; its "before" number may be optimistic. The 99.57% in the README was measured on the original split.

<details><summary>Per-class top-1, before vs after</summary>

| PlantDoc class | Images | Before | After |
|---|---|---|---|
| Apple Scab Leaf | 10 | 20% | 30% |
| Apple leaf | 9 | 33% | 78% |
| Apple rust leaf | 10 | 0% | 70% |
| Bell_pepper leaf spot | 9 | 33% | 67% |
| Bell_pepper leaf | 8 | 62% | 75% |
| Blueberry leaf | 11 | 45% | 64% |
| Cherry leaf | 10 | 0% | 20% |
| Corn Gray leaf spot | 4 | 75% | 50% |
| Corn leaf blight | 12 | 25% | 58% |
| Corn rust leaf | 10 | 0% | 90% |
| Peach leaf | 9 | 33% | 78% |
| Potato leaf early blight | 8 | 50% | 38% |
| Potato leaf late blight | 8 | 0% | 62% |
| Raspberry leaf | 7 | 86% | 100% |
| Soyabean leaf | 8 | 25% | 38% |
| Squash Powdery mildew leaf | 6 | 33% | 100% |
| Strawberry leaf | 8 | 0% | 100% |
| Tomato Early blight leaf | 9 | 89% | 78% |
| Tomato Septoria leaf spot | 11 | 18% | 91% |
| Tomato leaf bacterial spot | 9 | 0% | 0% |
| Tomato leaf late blight | 10 | 30% | 40% |
| Tomato leaf mosaic virus | 10 | 0% | 10% |
| Tomato leaf yellow virus | 6 | 0% | 67% |
| Tomato leaf | 8 | 12% | 38% |
| Tomato mold leaf | 6 | 0% | 50% |
| grape leaf black rot | 8 | 12% | 88% |
| grape leaf | 12 | 92% | 92% |

</details>

Full fine-tuned results: [results_finetuned.md](results_finetuned.md)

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

