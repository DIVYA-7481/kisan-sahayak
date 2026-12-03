"""Helpers shared by the NER and intent fine-tuning scripts."""
from __future__ import annotations

from typing import Any


def restore_output_scale(model: Any, log: Any = None) -> None:
    """Rescale a collapsed final LayerNorm (MuRIL: mean |gamma| ~0.015, output norm ~0.6 vs ~8 in the
    layers below). Multiplying gamma and beta by one factor keeps every feature's direction and relative
    weight but gives the new head normally scaled inputs; without it the head learns very slowly."""
    import torch

    try:
        norm = model.base_model.encoder.layer[-1].output.LayerNorm
    except AttributeError:
        return
    mean_gamma = float(norm.weight.abs().mean())
    if mean_gamma >= 0.1:
        return
    scale = 1.0 / mean_gamma
    with torch.no_grad():
        norm.weight.mul_(scale)
        norm.bias.mul_(scale)
    if log:
        log(f"  final LayerNorm |gamma| was {mean_gamma:.4f}; rescaled by {scale:.1f}")
