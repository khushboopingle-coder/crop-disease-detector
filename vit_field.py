"""A small ViT-Base (google/vit-base-patch16-224-in21k) in plain PyTorch, with our LoRA adapter merged in.

Written out here so the app does not need the "transformers" library (about 150 MB of memory).
The big weight tables are stored in half precision and widened one at a time while calculating.
"""
import json
import struct

import torch
import torch.nn as nn
import torch.nn.functional as F

REPO = "google/vit-base-patch16-224-in21k"
DIM, HEADS, DEPTH = 768, 12, 12


class HalfLinear(nn.Module):
    def __init__(self, weight, bias):
        super().__init__()
        self.register_buffer("weight", weight.to(torch.bfloat16))
        self.register_buffer("bias", bias.to(torch.bfloat16))

    def forward(self, x):
        return F.linear(x, self.weight.float(), self.bias.float())


class Block(nn.Module):
    def __init__(self, take, lora):
        super().__init__()
        linear = lambda name: HalfLinear(take(name + ".weight"), take(name + ".bias"))
        self.q, self.k, self.v = (linear("attention.attention." + n) for n in ("query", "key", "value"))
        self.q.weight += lora["q"].to(torch.bfloat16)
        self.v.weight += lora["v"].to(torch.bfloat16)
        self.out = linear("attention.output.dense")
        self.up, self.down = linear("intermediate.dense"), linear("output.dense")
        self.norm1, self.norm2 = (_norm(take, n) for n in ("layernorm_before", "layernorm_after"))

    def forward(self, x, keep=None):
        n, t, _ = x.shape
        h = self.norm1(x)
        split = lambda y: y.view(n, t, HEADS, DIM // HEADS).transpose(1, 2)
        q, k, v = split(self.q(h)), split(self.k(h)), split(self.v(h))
        attn = torch.softmax(q @ k.transpose(-1, -2) / (DIM // HEADS) ** 0.5, -1)
        if keep is not None:                 # for the heatmap
            keep.append(attn)
        x = x + self.out((attn @ v).transpose(1, 2).reshape(n, t, DIM))
        return x + self.down(F.gelu(self.up(self.norm2(x))))


def _norm(take, name):
    norm = nn.LayerNorm(DIM, eps=1e-12)
    norm.load_state_dict({"weight": take(name + ".weight"), "bias": take(name + ".bias")})
    return norm


def _reader(path):
    """Reads one tensor at a time from a .safetensors file, so the file is never all in memory."""
    f = open(path, "rb")
    size = struct.unpack("<Q", f.read(8))[0]
    header = json.loads(f.read(size))

    def take(name):
        info = header[name]
        if info["dtype"] != "F32":
            raise RuntimeError(f"unexpected number type in {name}")
        start, end = info["data_offsets"]
        f.seek(8 + size + start)
        data = bytearray(end - start)
        f.readinto(data)
        return torch.frombuffer(data, dtype=torch.float32).reshape(info["shape"])

    return take, f


class FieldViT(nn.Module):
    def __init__(self, adapter_dir):
        super().__init__()
        from huggingface_hub import hf_hub_download      # downloads once (about 330 MB), then cached
        from safetensors.torch import load_file
        cfg = json.loads((adapter_dir / "adapter_config.json").read_text(encoding="utf-8"))
        extra = load_file(str(adapter_dir / "adapter_model.safetensors"))
        scale = cfg["lora_alpha"] / cfg["r"]

        def lora(i, which):                  # merge: W = W + B.A.alpha/r
            name = f"base_model.model.vit.layers.{i}.attention.{which}_proj."
            return (extra[name + "lora_B.weight"] @ extra[name + "lora_A.weight"]) * scale

        take, f = _reader(hf_hub_download(REPO, "model.safetensors"))
        with f, torch.no_grad():
            self.register_buffer("cls", take("embeddings.cls_token"))
            self.register_buffer("pos", take("embeddings.position_embeddings"))
            self.patch = nn.Conv2d(3, DIM, 16, 16)
            self.patch.load_state_dict({n: take("embeddings.patch_embeddings.projection." + n) for n in ("weight", "bias")})
            self.layers = nn.ModuleList(
                Block(lambda name, i=i: take(f"encoder.layer.{i}.{name}"), {w: lora(i, w) for w in ("q", "v")})
                for i in range(DEPTH))
            self.norm = _norm(take, "layernorm")
        self.head = nn.Linear(DIM, extra["base_model.model.classifier.bias"].shape[0])
        self.head.load_state_dict({n: extra["base_model.model.classifier." + n] for n in ("weight", "bias")})
        self.eval().requires_grad_(False)

    def forward(self, pixels, keep_from=None, keep=None):
        """keep_from: from this layer on, track gradients and collect the attention maps (for the heatmap)."""
        x = self.patch(pixels).flatten(2).transpose(1, 2)
        x = torch.cat([self.cls.expand(len(x), -1, -1), x], 1) + self.pos
        for i, layer in enumerate(self.layers):
            if i == keep_from:
                torch.set_grad_enabled(True)       # the caller's "with no_grad()" restores this
                x = x.detach().requires_grad_(True)
            layer_keep = keep if keep_from is not None and i >= keep_from else None
            x = layer(x, layer_keep)
        return self.head(self.norm(x)[:, 0])
