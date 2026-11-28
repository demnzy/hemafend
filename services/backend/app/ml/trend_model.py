from pathlib import Path
from typing import Sequence, Tuple

import numpy as np
import torch
import torch.nn as nn

TREND_LABELS = [
    "STABLE",
    "RISING_DRIFT",
    "ERRATIC_VARIABILITY",
    "ELEVATED_SUSTAINED",
    "ACUTE_CRISIS",
]

WINDOW_SIZE = 6
MODEL_WEIGHTS_PATH = Path(__file__).resolve().parent / "hema_trend_net.pt"


def classify_bp_aha(systolic: int, diastolic: int) -> Tuple[str, int]:
    """
    Deterministic AHA/ACC clinical blood pressure staging & wearable beep code.
    Safety-critical thresholds always take precedence over ML trend inference.
    """
    if systolic >= 180 or diastolic >= 120:
        return "CRISIS", 4
    if systolic >= 140 or diastolic >= 90:
        return "STAGE_2", 3
    if systolic >= 130 or diastolic >= 80:
        return "STAGE_1", 2
    if systolic >= 120 and diastolic < 80:
        return "ELEVATED", 2
    return "NORMAL", 1


class HemaTrendNet(nn.Module):
    """
    Lightweight 1D-CNN + MLP for short-window hypertension trend inference.
    Designed to mirror a TinyML-ready architecture (~3k parameters).
    """

    def __init__(self, num_features: int = 4, num_classes: int = len(TREND_LABELS)):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv1d(in_channels=num_features, out_channels=16, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.Conv1d(in_channels=16, out_channels=24, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.AdaptiveAvgPool1d(1),
        )
        self.head = nn.Sequential(
            nn.Flatten(),
            nn.Linear(24, 16),
            nn.ReLU(),
            nn.Linear(16, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x shape: (batch, window_size, num_features) -> (batch, num_features, window_size)
        x = x.permute(0, 2, 1)
        return self.head(self.conv(x))


def encode_window(readings: Sequence[Tuple[int, int, int]]) -> np.ndarray:
    """
    Encode a sequence of (systolic, diastolic, heart_rate) into a normalized (1, 6, 4) array.
    Pads at the front with the earliest reading if fewer than WINDOW_SIZE readings exist.
    """
    if not readings:
        readings = [(120, 80, 72)]
    padded = list(readings[-WINDOW_SIZE:])
    while len(padded) < WINDOW_SIZE:
        padded.insert(0, padded[0])

    features = []
    for sys, dia, hr in padded:
        pp = max(sys - dia, 10)
        features.append([sys / 200.0, dia / 130.0, hr / 150.0, pp / 100.0])
    return np.array([features], dtype=np.float32)


class TrendInferenceEngine:
    """Loads the trained PyTorch model (or falls back gracefully) to infer BP trends."""

    def __init__(self, weights_path: Path = MODEL_WEIGHTS_PATH):
        self.model = HemaTrendNet()
        self.weights_loaded = False
        if weights_path.exists():
            state = torch.load(weights_path, map_location="cpu", weights_only=True)
            self.model.load_state_dict(state)
            self.weights_loaded = True
        self.model.eval()

    def predict(self, readings: Sequence[Tuple[int, int, int]]) -> Tuple[str, float]:
        """Return (trend_label, confidence) for the latest reading window."""
        latest_sys, latest_dia, _ = readings[-1]
        stage, _ = classify_bp_aha(latest_sys, latest_dia)
        if stage == "CRISIS":
            return "ACUTE_CRISIS", 0.99

        if not self.weights_loaded:
            # Deterministic heuristic fallback before weights are trained
            if len(readings) >= 3:
                sys_vals = [r[0] for r in readings[-WINDOW_SIZE:]]
                if sys_vals[-1] - sys_vals[0] >= 15:
                    return "RISING_DRIFT", 0.82
                if float(np.std(sys_vals)) >= 14.0:
                    return "ERRATIC_VARIABILITY", 0.78
            if stage in ("STAGE_1", "STAGE_2"):
                return "ELEVATED_SUSTAINED", 0.80
            return "STABLE", 0.85

        x = torch.from_numpy(encode_window(readings))
        with torch.no_grad():
            logits = self.model(x)
            probs = torch.softmax(logits, dim=-1)[0]
            idx = int(torch.argmax(probs).item())
            return TREND_LABELS[idx], round(float(probs[idx].item()), 4)


trend_engine = TrendInferenceEngine()
