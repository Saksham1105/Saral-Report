"""Deterministic photo-like distortion pipeline for synthetic lab reports."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np
from PIL import Image


def apply_photo_distortion(
    image: Image.Image,
    rng: np.random.Generator,
    cfg: dict[str, Any],
) -> Image.Image:
    """Apply deterministic rotation, shadow gradient, blur, and Gaussian noise."""
    arr = np.array(image.convert("RGB"), dtype=np.uint8)
    height, width = arr.shape[:2]

    rot_min, rot_max = cfg.get("rotation_deg", [-2.5, 2.5])
    angle = float(rng.uniform(rot_min, rot_max))
    matrix = cv2.getRotationMatrix2D((width / 2.0, height / 2.0), angle, 1.0)
    arr = cv2.warpAffine(
        arr,
        matrix,
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(248, 248, 246),
    )

    sh_min, sh_max = cfg.get("shadow_alpha", [0.72, 0.98])
    x_grad = np.linspace(float(rng.uniform(sh_min, 1.0)), float(rng.uniform(sh_min, 1.0)), width)
    y_grad = np.linspace(float(rng.uniform(sh_min, 1.0)), 1.0, height)
    mask = np.outer(y_grad, x_grad)[:, :, None]
    arr_f = arr.astype(np.float32) * mask.astype(np.float32)

    if float(rng.random()) < float(cfg.get("blur_prob", 0.7)):
        k = int(cfg.get("blur_kernel", 3))
        if k % 2 == 0:
            k += 1
        arr_f = cv2.GaussianBlur(arr_f, (k, k), 0)

    sig_min, sig_max = cfg.get("noise_sigma", [3.0, 7.5])
    sigma = float(rng.uniform(sig_min, sig_max))
    noise = rng.normal(0.0, sigma, size=arr_f.shape).astype(np.float32)
    arr_out = np.clip(arr_f + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr_out)
