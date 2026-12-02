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
