"""Evaluate the PlantVillage-trained ResNet-50 on PlantDoc real-field test images.

Usage:
    python real_world_test/evaluate_plantdoc.py <path/to/PlantDoc-Dataset/test>
    python real_world_test/evaluate_plantdoc.py <test_dir> --model best_model_plantdoc.pth --tag finetuned

PlantDoc: https://github.com/pratikkayal/PlantDoc-Dataset (CC BY 4.0)
Only PlantDoc classes that have a PlantVillage equivalent are evaluated.
The model still predicts over all 38 PlantVillage classes (as in the app).
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn as nn
import torchvision.models as models
import torchvision.transforms as transforms
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent

# PlantDoc folder name -> PlantVillage class name
CLASS_MAP = {
    "Apple Scab Leaf": "Apple___Apple_scab",
    "Apple leaf": "Apple___healthy",
    "Apple rust leaf": "Apple___Cedar_apple_rust",
    "Bell_pepper leaf spot": "Pepper,_bell___Bacterial_spot",
    "Bell_pepper leaf": "Pepper,_bell___healthy",
    "Blueberry leaf": "Blueberry___healthy",
    "Cherry leaf": "Cherry_(including_sour)___healthy",
    "Corn Gray leaf spot": "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
    "Corn leaf blight": "Corn_(maize)___Northern_Leaf_Blight",
    "Corn rust leaf": "Corn_(maize)___Common_rust_",
    "Peach leaf": "Peach___healthy",
    "Potato leaf early blight": "Potato___Early_blight",
    "Potato leaf late blight": "Potato___Late_blight",
    "Raspberry leaf": "Raspberry___healthy",
    "Soyabean leaf": "Soybean___healthy",
    "Squash Powdery mildew leaf": "Squash___Powdery_mildew",
    "Strawberry leaf": "Strawberry___healthy",
    "Tomato Early blight leaf": "Tomato___Early_blight",
    "Tomato Septoria leaf spot": "Tomato___Septoria_leaf_spot",
    "Tomato leaf bacterial spot": "Tomato___Bacterial_spot",
    "Tomato leaf late blight": "Tomato___Late_blight",
    "Tomato leaf mosaic virus": "Tomato___Tomato_mosaic_virus",
    "Tomato leaf yellow virus": "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato leaf": "Tomato___healthy",
    "Tomato mold leaf": "Tomato___Leaf_Mold",
    "grape leaf black rot": "Grape___Black_rot",
    "grape leaf": "Grape___healthy",
    # "Tomato two spotted spider mites leaf" exists only in PlantDoc's train split.
}


def crop(name):
    return name.split("___")[0]


def main(test_dir, model_path=ROOT / "best_model.pth", tag=""):
    test_dir = Path(test_dir)
    suffix = f"_{tag}" if tag else ""
    class_names = json.loads((ROOT / "class_names.json").read_text())
    idx = {c: i for i, c in enumerate(class_names)}

    # Same architecture and preprocessing as app.py
    model = models.resnet50(weights=None)
    model.fc = nn.Sequential(nn.Linear(2048, 512), nn.ReLU(), nn.Dropout(0.4), nn.Linear(512, 38))
    model.load_state_dict(torch.load(model_path, map_location="cpu"))
    model.eval()
    tf = transforms.Compose([
        transforms.Resize(256), transforms.CenterCrop(224), transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    y_true, top3, skipped = [], [], []
    unmapped = sorted(d.name for d in test_dir.iterdir() if d.is_dir() and d.name not in CLASS_MAP)
    with torch.no_grad():
        for pd_name, pv_name in CLASS_MAP.items():
            folder = test_dir / pd_name
            if not folder.is_dir():
                continue
            for img_path in sorted(folder.iterdir()):
                try:
                    img = Image.open(img_path).convert("RGB")
                except Exception:
                    skipped.append(img_path.name)
                    continue
                probs = torch.softmax(model(tf(img).unsqueeze(0)), 1)[0]
                y_true.append(idx[pv_name])
                top3.append(probs.topk(3).indices.tolist())

    y_true = np.array(y_true)
    top3 = np.array(top3)
    y_pred = top3[:, 0]
    n = len(y_true)
    acc = (y_pred == y_true).mean()
    top3_acc = (top3 == y_true[:, None]).any(1).mean()
    crop_acc = np.mean([crop(class_names[p]) == crop(class_names[t]) for p, t in zip(y_pred, y_true)])

    # Per-class
    rows = []
    for pd_name, pv_name in CLASS_MAP.items():
        m = y_true == idx[pv_name]
        if m.sum() == 0:
            continue
        rows.append((pd_name, pv_name, int(m.sum()), int((y_pred[m] == y_true[m]).sum()),
                     float((top3[m] == y_true[m][:, None]).any(1).mean())))

    # Confusion matrix: rows = true (evaluated classes), cols = all 38 predicted classes
    true_ids = [idx[pv] for _, pv, *_ in rows]
    cm = np.zeros((len(true_ids), len(class_names)), dtype=int)
    for t, p in zip(y_true, y_pred):
        cm[true_ids.index(t), p] += 1
    short = [c.replace("_(including_sour)", "").replace("_(maize)", "").replace(",_bell", "")
              .replace("___", ": ").replace("_", " ") for c in class_names]
    fig, ax = plt.subplots(figsize=(18, 11))
    ax.imshow(cm, cmap="Greens", aspect="auto")
    ax.set_xticks(range(len(class_names)), short, rotation=90, fontsize=8)
    ax.set_yticks(range(len(true_ids)), [short[i] for i in true_ids], fontsize=8)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=7,
                        color="white" if cm[i, j] > cm.max() / 2 else "black")
        # outline the correct cell for each true class
        ax.add_patch(plt.Rectangle((true_ids[i] - 0.5, i - 0.5), 1, 1, fill=False, ec="#d62728", lw=1))
    ax.set_xlabel("Predicted (all 38 PlantVillage classes)")
    ax.set_ylabel("True class (PlantDoc test, mapped)")
    ax.set_title(f"Krushi Guard ResNet-50{' (' + tag + ')' if tag else ''} on PlantDoc field images - "
                 f"top-1 {acc:.1%}, top-3 {top3_acc:.1%}, n={n}  (red box = correct class)")
    fig.tight_layout()
    fig.savefig(OUT / f"confusion_matrix{suffix}.png", dpi=130)

    # Most common predictions overall (reveals bias toward a few classes)
    vals, counts = np.unique(y_pred, return_counts=True)
    common = sorted(zip(counts, vals), reverse=True)[:5]

    lines = [
        "# Real-world test: PlantDoc field images",
        "",
        f"Model: `{Path(model_path).name}` (ResNet-50, 38 PlantVillage classes), same preprocessing as `app.py`.",
        "Data: [PlantDoc](https://github.com/pratikkayal/PlantDoc-Dataset) `test/` split - real photos of leaves",
        "in fields and gardens, with cluttered backgrounds, varied lighting and often several leaves per image.",
        f"All {len(rows)} PlantDoc test classes that have a PlantVillage equivalent were used"
        + (f" (not mapped: {', '.join(unmapped)})." if unmapped else "."),
        "The model predicts over all 38 classes, exactly as in the app.",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Images evaluated | {n} |",
        f"| Top-1 accuracy | **{acc:.1%}** |",
        f"| Top-3 accuracy | {top3_acc:.1%} |",
        f"| Correct crop (any disease) | {crop_acc:.1%} |",
        "| PlantVillage validation accuracy (for comparison) | 99.57% |",
        "",
        "## Per-class accuracy",
        "",
        "| PlantDoc class | Mapped PlantVillage class | Images | Top-1 correct | Top-1 acc | Top-3 acc |",
        "|---|---|---|---|---|---|",
    ]
    for pd_name, pv_name, cnt, correct, t3 in rows:
        lines.append(f"| {pd_name} | `{pv_name}` | {cnt} | {correct} | {correct / cnt:.0%} | {t3:.0%} |")
    lines += [
        "",
        "## Most frequent predictions",
        "",
        *[f"- `{class_names[v]}`: {c} of {n} images ({c / n:.0%})" for c, v in common],
        "",
        f"![Confusion matrix](confusion_matrix{suffix}.png)",
        "",
        "## Notes",
        "",
        "- The PlantDoc test split is small (4-12 images per class), so per-class numbers are noisy.",
        "- PlantDoc's plain \"<crop> leaf\" classes are mapped to the PlantVillage `healthy` class.",
        "- PlantDoc images were collected from the web and contain some label noise.",
        f"- Images that could not be opened: {len(skipped)}.",
        "",
        "Reproduce: `python real_world_test/evaluate_plantdoc.py <PlantDoc-Dataset>/test`",
    ]
    (OUT / f"results{suffix}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"n={n} top1={acc:.4f} top3={top3_acc:.4f} crop={crop_acc:.4f} skipped={len(skipped)} unmapped={unmapped}")
    for r in rows:
        print(r)
    print("common:", [(class_names[v], int(c)) for c, v in common])
    metrics = {"n": int(n), "top1": float(acc), "top3": float(top3_acc), "crop": float(crop_acc),
               "per_class": {r[0]: {"n": r[2], "top1": r[3] / r[2], "top3": r[4]} for r in rows}}
    print("METRICS_JSON " + json.dumps(metrics))
    return metrics


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("test_dir", help="path to PlantDoc-Dataset/test")
    ap.add_argument("--model", default=str(ROOT / "best_model.pth"), help="weights to evaluate")
    ap.add_argument("--tag", default="", help="suffix for output files, e.g. 'finetuned' -> results_finetuned.md")
    args = ap.parse_args()
    main(args.test_dir, args.model, args.tag)
