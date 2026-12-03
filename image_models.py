"""The two leaf models, with only ONE of them in memory at a time (Streamlit's free plan has ~1 GB).

lab   : ResNet-50 (best_model.pth), 38 classes, trained on lab photos           -> model_core.py
field : ViT base + our LoRA adapter, 28 classes, fine-tuned on PlantDoc field photos
        The adapter is merged into the base weights, so no extra library (peft) is needed.

Nothing is loaded until the first photo is checked. Imported lazily by the app (torch is slow).
"""
import ctypes
import gc
import json
import os
import sys
import threading
from pathlib import Path

import cv2
import numpy as np
import torch
import torchvision.transforms as T
from PIL import Image

import kisan_kb
import model_core

HERE = Path(__file__).parent
ADAPTER = HERE / "real_world_test" / "krushi-guard-plantdoc-lora"
LAB_CLASSES = json.loads((HERE / "class_names.json").read_text(encoding="utf-8"))
_map = json.loads((ADAPTER / "label_mapping.json").read_text(encoding="utf-8"))
FIELD_CLASSES = [_map["id2label"][str(i)] for i in range(len(_map["id2label"]))]
NOT_IN_FIELD = [c for c in LAB_CLASSES if c not in FIELD_CLASSES]    # the 10 the field model never saw

# On a small server (under 3000 MB, e.g. Streamlit's free plan) the field model's big weight tables are
# STORED in half precision (saves about 160 MB) and widened one at a time while calculating. Calculating
# in half precision itself was tried and was far too slow on an ordinary CPU.
SMALL_SERVER = 0 < (kisan_kb.memory_limit_mb() or 0) < 3000
HEAT_LAYERS = 4            # the heatmap looks back through the last 4 layers (less memory than all 12)
field_transform = T.Compose([T.Resize(256), T.CenterCrop(224), T.ToTensor(), T.Normalize([0.5] * 3, [0.5] * 3)])

_slot = {"name": None, "model": None}
_lock = threading.Lock()      # one photo at a time: a model is never swapped while another visitor uses it


class _HalfLinear(torch.nn.Linear):
    def forward(self, x):
        return torch.nn.functional.linear(x, self.weight.float(), None if self.bias is None else self.bias.float())


def _load_field():
    from safetensors.torch import load_file
    from transformers import ViTForImageClassification
    cfg = json.loads((ADAPTER / "adapter_config.json").read_text(encoding="utf-8"))
    model = ViTForImageClassification.from_pretrained(
        cfg["base_model_name_or_path"], num_labels=len(FIELD_CLASSES), ignore_mismatched_sizes=True,
        dtype=torch.float32)
    weights = load_file(str(ADAPTER / "adapter_model.safetensors"))
    modules = dict(model.named_modules())
    scale = cfg["lora_alpha"] / cfg["r"]
    merged = 0
    with torch.no_grad():
        for key, a in weights.items():
            if not key.endswith(".lora_A.weight"):
                continue
            name = key.removeprefix("base_model.model.").removesuffix(".lora_A.weight")
            b = weights[key.replace(".lora_A.", ".lora_B.")]
            modules[name].weight += ((b @ a) * scale)     # merge: W = W + B·A·alpha/r
            merged += 1
        model.classifier.weight.copy_(weights["base_model.model.classifier.weight"])
        model.classifier.bias.copy_(weights["base_model.model.classifier.bias"])
    if merged != 24:       # 12 layers x (query, value)
        raise RuntimeError(f"LoRA adapter did not fit the base model ({merged} of 24 parts merged)")
    if SMALL_SERVER:
        for m in model.modules():
            if type(m) is torch.nn.Linear:
                m.__class__ = _HalfLinear
                m.weight.data = m.weight.data.to(torch.bfloat16)
    model.set_attn_implementation("eager")      # so the attention maps can be read for the heatmap
    return model.eval().requires_grad_(False)


def _load_lab():
    return model_core.load_model()[0]


def _free_memory():
    gc.collect()
    if sys.platform.startswith("linux"):       # hand freed memory back to the system
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except OSError:
            pass


def _get(name):
    if _slot["name"] != name:
        _slot.update(name=None, model=None)    # drop the other model BEFORE loading the new one
        _free_memory()
        _slot.update(model=_load_field() if name == "field" else _load_lab(), name=name)
        _free_memory()
    return _slot["model"]


def _overlay(cam, tensor, mean, std):
    cam = cam - cam.min()
    if cam.max() > 0:
        cam = cam / cam.max()
    cam = cv2.resize((cam * 255).astype(np.uint8), (224, 224))
    heat = cv2.cvtColor(cv2.applyColorMap(cam, cv2.COLORMAP_JET), cv2.COLOR_BGR2RGB)
    orig = tensor[0].permute(1, 2, 0).numpy() * np.array(std) + np.array(mean)
    orig = np.clip(orig * 255, 0, 255).astype(np.uint8)
    return Image.fromarray(cv2.addWeighted(orig, 0.55, heat, 0.45, 0))


def _field_run(model, tensor):
    """(probabilities, heatmap). Heatmap = gradient-weighted attention rollout over the last layers: which
    of the 14x14 patches got the attention that pushed the chosen answer up."""
    layers = model.vit.layers[-HEAT_LAYERS:]
    attn = []

    def start_gradients(module, args):             # nothing before this point needs gradients
        torch.set_grad_enabled(True)
        return (args[0].detach().requires_grad_(True), *args[1:])

    hooks = [layers[0].register_forward_pre_hook(start_gradients)]
    hooks += [layer.attention.register_forward_hook(lambda m, i, o: attn.append(o[1])) for layer in layers]
    try:
        with torch.no_grad():                      # restores the setting afterwards
            logits = model(pixel_values=tensor).logits[0]
            probs = torch.softmax(logits.detach(), 0)
            grads = torch.autograd.grad(logits[int(probs.argmax())], attn)
    finally:
        for h in hooks:
            h.remove()
    rollout = torch.eye(attn[0].shape[-1])
    for a, g in zip(attn, grads):
        step = torch.relu(a[0].detach() * g[0]).mean(0)       # average over the attention heads
        rollout = rollout + step @ rollout
    cam = rollout[0, 1:].reshape(14, 14).numpy()                      # [CLS] token -> picture patches
    return probs, _overlay(cam, tensor, [0.5] * 3, [0.5] * 3)


def check(image, field):
    """Check one RGB photo. Returns pred, conf (%), top3, gradcam picture and which model answered."""
    with _lock:
        name = "field" if field else "lab"
        model = _get(name)
        if field:
            classes = FIELD_CLASSES
            probs, heat = _field_run(model, field_transform(image).unsqueeze(0))
        else:
            classes = LAB_CLASSES
            tensor = model_core.transform(image).unsqueeze(0)
            with torch.no_grad():
                probs = torch.softmax(model(tensor), 1)[0]
            heat = model_core.generate_gradcam(model, tensor, int(probs.argmax()))
            model.zero_grad(set_to_none=True)          # free the gradients again
        top = torch.topk(probs, 3)
        top3 = [(classes[i], v * 100) for v, i in zip(top.values.tolist(), top.indices.tolist())]
    return {"pred": top3[0][0], "conf": top3[0][1], "top3": top3, "gradcam": heat, "model": name}


def loaded():
    return _slot["name"]


def memory_mb():
    """(memory this app uses now, highest so far) in MB, or (None, None)."""
    try:
        if os.name == "nt":
            from ctypes import wintypes

            class Counters(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                    (n, ctypes.c_size_t) for n in ("peak", "now", "a", "b", "c", "d", "e", "f")]

            c = Counters(cb=ctypes.sizeof(Counters))
            kernel = ctypes.windll.kernel32
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
            kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb)
            return c.now // 2**20, c.peak // 2**20
        status = Path("/proc/self/status").read_text()
        get = lambda k: int(status.split(k + ":")[1].split()[0]) // 1024
        return get("VmRSS"), get("VmHWM")
    except Exception:
        return None, None
