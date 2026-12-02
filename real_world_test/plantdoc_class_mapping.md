# PlantDoc → PlantVillage class mapping

The same mapping is used by `evaluate_plantdoc.py`, `finetune_plantdoc_kaggle.ipynb` and `lora_plantdoc_kaggle.ipynb`.
PlantDoc's plain "<crop> leaf" folders are healthy leaves.
The notebook also writes `class_mapping.md`, which adds the photo counts per folder.

| PlantDoc folder | PlantVillage class (app) |
|---|---|
| Apple Scab Leaf | `Apple___Apple_scab` |
| Apple leaf | `Apple___healthy` |
| Apple rust leaf | `Apple___Cedar_apple_rust` |
| Bell_pepper leaf spot | `Pepper,_bell___Bacterial_spot` |
| Bell_pepper leaf | `Pepper,_bell___healthy` |
| Blueberry leaf | `Blueberry___healthy` |
| Cherry leaf | `Cherry_(including_sour)___healthy` |
| Corn Gray leaf spot | `Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot` |
| Corn leaf blight | `Corn_(maize)___Northern_Leaf_Blight` |
| Corn rust leaf | `Corn_(maize)___Common_rust_` |
| Peach leaf | `Peach___healthy` |
| Potato leaf early blight | `Potato___Early_blight` |
| Potato leaf late blight | `Potato___Late_blight` |
| Raspberry leaf | `Raspberry___healthy` |
| Soyabean leaf | `Soybean___healthy` |
| Squash Powdery mildew leaf | `Squash___Powdery_mildew` |
| Strawberry leaf | `Strawberry___healthy` |
| Tomato Early blight leaf | `Tomato___Early_blight` |
| Tomato Septoria leaf spot | `Tomato___Septoria_leaf_spot` |
| Tomato leaf bacterial spot | `Tomato___Bacterial_spot` |
| Tomato leaf late blight | `Tomato___Late_blight` |
| Tomato leaf mosaic virus | `Tomato___Tomato_mosaic_virus` |
| Tomato leaf yellow virus | `Tomato___Tomato_Yellow_Leaf_Curl_Virus` |
| Tomato leaf | `Tomato___healthy` |
| Tomato mold leaf | `Tomato___Leaf_Mold` |
| Tomato two spotted spider mites leaf | `Tomato___Spider_mites Two-spotted_spider_mite` (train only, no test photos) |
| grape leaf black rot | `Grape___Black_rot` |
| grape leaf | `Grape___healthy` |

**PlantDoc folders with no match:** none. All 28 PlantDoc classes map to an app class.

**App (PlantVillage) classes with no PlantDoc photos (10).** The LoRA model cannot learn these; the ResNet still knows them:

- `Apple___Black_rot`
- `Cherry_(including_sour)___Powdery_mildew`
- `Corn_(maize)___healthy`
- `Grape___Esca_(Black_Measles)`
- `Grape___Leaf_blight_(Isariopsis_Leaf_Spot)`
- `Orange___Haunglongbing_(Citrus_greening)`
- `Peach___Bacterial_spot`
- `Potato___healthy`
- `Strawberry___Leaf_scorch`
- `Tomato___Target_Spot`

So the LoRA model has **28 classes**; 27 of them have test photos.
