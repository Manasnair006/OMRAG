from __future__ import annotations
from ..config import settings
from .model_manager import mm, device


def _load():
    import open_clip
    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained=str(settings.clip_path))
    model.eval().to(device())
    return model, preprocess, open_clip.get_tokenizer("ViT-B-32")


def embed_image(path: str) -> list[float]:
    import torch
    from PIL import Image
    with mm.use("clip", _load) as (model, pre, _):
        with torch.no_grad():
            x = pre(Image.open(path).convert("RGB")).unsqueeze(0).to(device())
            v = model.encode_image(x)
            return (v / v.norm(dim=-1, keepdim=True))[0].cpu().tolist()


def embed_text(text: str) -> list[float]:
    import torch
    with mm.use("clip", _load) as (model, _, tok):
        with torch.no_grad():
            v = model.encode_text(tok([text]).to(device()))
            return (v / v.norm(dim=-1, keepdim=True))[0].cpu().tolist()
