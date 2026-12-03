"""The AI model: ResNet-50 loading, Grad-CAM and the image transform.

ResNet-50 and the image transform are written out here (same layer names and same numbers as
torchvision's) because importing torchvision costs about 100 MB of memory.
"""
import json

import torch
import torch.nn as nn
from PIL import Image
import numpy as np
import cv2


def make_transform(mean, std):
    """Resize the short side to 256, cut out the middle 224x224, scale and normalise."""
    mean_t, std_t = (torch.tensor(v).view(3, 1, 1) for v in (mean, std))

    def apply(image):
        w, h = image.size
        size = (256, int(256 * h / w)) if w <= h else (int(256 * w / h), 256)
        image = image.resize(size, Image.BILINEAR)
        left, top = int(round((size[0] - 224) / 2.0)), int(round((size[1] - 224) / 2.0))
        image = image.crop((left, top, left + 224, top + 224))
        pixels = torch.from_numpy(np.array(image, dtype=np.uint8)).permute(2, 0, 1).float().div(255)
        return (pixels - mean_t) / std_t

    return apply


class Bottleneck(nn.Module):
    def __init__(self, inp, mid, stride, downsample):
        super().__init__()
        out = mid * 4
        self.conv1, self.bn1 = nn.Conv2d(inp, mid, 1, bias=False), nn.BatchNorm2d(mid)
        self.conv2, self.bn2 = nn.Conv2d(mid, mid, 3, stride, 1, bias=False), nn.BatchNorm2d(mid)
        self.conv3, self.bn3 = nn.Conv2d(mid, out, 1, bias=False), nn.BatchNorm2d(out)
        self.downsample = nn.Sequential(nn.Conv2d(inp, out, 1, stride, bias=False),
                                        nn.BatchNorm2d(out)) if downsample else None

    def forward(self, x):
        y = torch.relu(self.bn1(self.conv1(x)))
        y = torch.relu(self.bn2(self.conv2(y)))
        y = self.bn3(self.conv3(y))
        return torch.relu(y + (x if self.downsample is None else self.downsample(x)))


class ResNet50(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv1, self.bn1 = nn.Conv2d(3, 64, 7, 2, 3, bias=False), nn.BatchNorm2d(64)
        inp = 64
        for n, (mid, blocks, stride) in enumerate(((64, 3, 1), (128, 4, 2), (256, 6, 2), (512, 3, 2)), 1):
            layer = [Bottleneck(inp, mid, stride, True)]
            inp = mid * 4
            layer += [Bottleneck(inp, mid, 1, False) for _ in range(blocks - 1)]
            setattr(self, f"layer{n}", nn.Sequential(*layer))
        self.fc = nn.Sequential(nn.Linear(2048, 512), nn.ReLU(), nn.Dropout(0.4), nn.Linear(512, 38))

    def forward(self, x):
        x = nn.functional.max_pool2d(torch.relu(self.bn1(self.conv1(x))), 3, 2, 1)
        x = self.layer4(self.layer3(self.layer2(self.layer1(x))))
        return self.fc(x.mean(dim=(2, 3)))


def load_model():
    with open('class_names.json') as f:
        class_names = json.load(f)
    with torch.device("meta"):            # empty shell: the weights are not allocated twice
        model = ResNet50()
    model.load_state_dict(torch.load('best_model.pth', map_location='cpu', mmap=True), assign=True)
    model.eval()
    return model, class_names

def generate_gradcam(model, tensor, class_idx):
    # Gradients are only needed from the last convolution block onwards, so everything before it runs
    # without them (the same picture as full backpropagation, with far less memory).
    with torch.no_grad():
        x = nn.functional.max_pool2d(torch.relu(model.bn1(model.conv1(tensor))), 3, 2, 1)
        acts = model.layer4(model.layer3(model.layer2(model.layer1(x))))
    acts.requires_grad_(True)
    with torch.enable_grad():
        output = model.fc(acts.mean(dim=(2, 3)))
        grads = torch.autograd.grad(output[0, class_idx], acts)[0]
    acts = acts.detach()

    weights = grads.mean(dim=[2, 3], keepdim=True)

    cam = (weights * acts).sum(dim=1, keepdim=True)
    cam = torch.relu(cam)
    cam = cam.squeeze().numpy()

    cam = cam - cam.min()
    if cam.max() > 0:
        cam = cam / cam.max()
    cam = (cam * 255).astype(np.uint8)

    cam_resized = cv2.resize(cam, (224, 224))
    heatmap = cv2.applyColorMap(cam_resized, cv2.COLORMAP_JET)
    heatmap = cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)

    orig = tensor.squeeze().permute(1, 2, 0).numpy()
    orig = orig * np.array([0.229, 0.224, 0.225]) + np.array([0.485, 0.456, 0.406])
    orig = np.clip(orig * 255, 0, 255).astype(np.uint8)

    overlay = cv2.addWeighted(orig, 0.55, heatmap, 0.45, 0)
    return Image.fromarray(overlay)

transform = make_transform([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
