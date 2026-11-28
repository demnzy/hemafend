from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence, Tuple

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
RULE_VERSION = "RPT-RULES-v1.0"
MODEL_WEIGHTS_PATH = Path(__file__).resolve().parent / "hema_trend_net.pt"

SEVERE_SYMPTOMS = {"chest_pain", "confusion", "severe_headache", "weakness", "vision_change"}


@dataclass
class PatientThresholds:
    low_sys: int = 90
    advisory_sys: int = 135
    advisory_dia: int = 85
    urgent_sys: int = 160
    urgent_dia: int = 100
    emergency_sys: int = 180
    emergency_dia: int = 120


@dataclass
class SafetyEvaluation:
    tier: str  # NORMAL | LOW_BP | ADVISORY | URGENT | EMERGENCY
    beep_code: str  # NORMAL | LOW_BP | ADVISORY | URGENT | EMERGENCY | BAD_FIT
    rule_version: str
    rule_reason: str
    ml_trend_label: str
    ml_confidence: float
    ml_upgraded: bool
    pulse_flag: str  # NORMAL | LOW_PULSE | HIGH_PULSE


def evaluate_deterministic_rules(
    systolic: int,
    diastolic: int,
    heart_rate: int,
    symptoms: Sequence[str],
    quality_flag: str,
    thresholds: PatientThresholds,
) -> Tuple[str, str, str, str]:
    """
    Evaluate RPT 5-tier deterministic ruleset with hard-coded safety floor.
    Returns: (tier, beep_code, rule_reason, pulse_flag)
    """
    if quality_flag != "VALID":
        return "ADVISORY", "BAD_FIT", f"Quality check flagged {quality_flag}; re-measure recommended", "NORMAL"

    pulse_flag = "NORMAL"
    if heart_rate < 45:
        pulse_flag = "LOW_PULSE"
    elif heart_rate > 120:
        pulse_flag = "HIGH_PULSE"

    symptom_set = {s.strip().lower() for s in symptoms if s.strip()}
    has_severe_symptom = bool(symptom_set & SEVERE_SYMPTOMS)

    # Hard-coded crisis safety floor
    if systolic >= thresholds.emergency_sys or diastolic >= thresholds.emergency_dia:
        return (
            "EMERGENCY",
            "EMERGENCY",
            f"Hard crisis floor breached ({systolic}/{diastolic} >= {thresholds.emergency_sys}/{thresholds.emergency_dia})",
            pulse_flag,
        )

    if has_severe_symptom and (systolic >= thresholds.advisory_sys or diastolic >= thresholds.advisory_dia):
        matched = ", ".join(sorted(symptom_set & SEVERE_SYMPTOMS))
        return (
            "EMERGENCY",
            "EMERGENCY",
            f"Elevated BP ({systolic}/{diastolic}) with severe symptom(s): {matched}",
            pulse_flag,
        )

    if systolic < thresholds.low_sys:
        return (
            "LOW_BP",
            "LOW_BP",
            f"Low systolic BP ({systolic} < {thresholds.low_sys} mmHg)",
            pulse_flag,
        )

    if systolic >= thresholds.urgent_sys or diastolic >= thresholds.urgent_dia:
        return (
            "URGENT",
            "URGENT",
            f"Urgent threshold reached ({systolic}/{diastolic} >= {thresholds.urgent_sys}/{thresholds.urgent_dia})",
            pulse_flag,
        )

    if systolic >= thresholds.advisory_sys or diastolic >= thresholds.advisory_dia or pulse_flag != "NORMAL":
        reason = (
            f"Pulse anomaly ({heart_rate} bpm)"
            if pulse_flag != "NORMAL"
            else f"Advisory threshold ({systolic}/{diastolic} >= {thresholds.advisory_sys}/{thresholds.advisory_dia})"
        )
        return "ADVISORY", "ADVISORY", reason, pulse_flag

    return "NORMAL", "NORMAL", "Within patient target range", pulse_flag


class HemaTrendNet(nn.Module):
    """Lightweight 1D-CNN + MLP for short-window hypertension trend inference."""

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
        x = x.permute(0, 2, 1)
        return self.head(self.conv(x))


def encode_window(readings: Sequence[Tuple[int, int, int]]) -> np.ndarray:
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
    """
    Active Hybrid engine:
    1. Deterministic RPT rules establish the baseline tier & hard-coded crisis floor.
    2. PyTorch HemaTrendNet evaluates the recent window and can upgrade NORMAL/ADVISORY -> URGENT
       when sustained/rising drift is detected with high confidence.
    """

    def __init__(self, weights_path: Path = MODEL_WEIGHTS_PATH):
        self.model = HemaTrendNet()
        self.weights_loaded = False
        if weights_path.exists():
            state = torch.load(weights_path, map_location="cpu", weights_only=True)
            self.model.load_state_dict(state)
            self.weights_loaded = True
        self.model.eval()

    def predict_trend(self, readings: Sequence[Tuple[int, int, int]]) -> Tuple[str, float]:
        if not self.weights_loaded:
            if len(readings) >= 3:
                sys_vals = [r[0] for r in readings[-WINDOW_SIZE:]]
                if sys_vals[-1] - sys_vals[0] >= 15:
                    return "RISING_DRIFT", 0.82
                if float(np.std(sys_vals)) >= 14.0:
                    return "ERRATIC_VARIABILITY", 0.78
            return "STABLE", 0.85

        x = torch.from_numpy(encode_window(readings))
        with torch.no_grad():
            logits = self.model(x)
            probs = torch.softmax(logits, dim=-1)[0]
            idx = int(torch.argmax(probs).item())
            return TREND_LABELS[idx], round(float(probs[idx].item()), 4)

    def evaluate(
        self,
        readings: Sequence[Tuple[int, int, int]],
        symptoms: Sequence[str] = (),
        quality_flag: str = "VALID",
        thresholds: Optional[PatientThresholds] = None,
    ) -> SafetyEvaluation:
        th = thresholds or PatientThresholds()
        latest_sys, latest_dia, latest_hr = readings[-1]

        tier, beep_code, reason, pulse_flag = evaluate_deterministic_rules(
            latest_sys, latest_dia, latest_hr, symptoms, quality_flag, th
        )
        trend_label, conf = self.predict_trend(readings)

        ml_upgraded = False
        # Active Hybrid: PyTorch can upgrade NORMAL/ADVISORY -> URGENT, never downgrade EMERGENCY
        if (
            quality_flag == "VALID"
            and tier in ("NORMAL", "ADVISORY")
            and trend_label in ("RISING_DRIFT", "ELEVATED_SUSTAINED", "ACUTE_CRISIS")
            and conf >= 0.70
            and latest_sys >= 125
        ):
            tier = "URGENT"
            beep_code = "URGENT"
            ml_upgraded = True
            reason = f"{reason} | Upgraded to URGENT by HemaTrendNet ({trend_label}, {int(conf * 100)}%)"

        return SafetyEvaluation(
            tier=tier,
            beep_code=beep_code,
            rule_version=RULE_VERSION,
            rule_reason=reason,
            ml_trend_label=trend_label,
            ml_confidence=conf,
            ml_upgraded=ml_upgraded,
            pulse_flag=pulse_flag,
        )


trend_engine = TrendInferenceEngine()
