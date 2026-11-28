import httpx

from app.core.config import settings

FALLBACK_TIPS = {
    "STABLE": "Blood pressure is within your target range. Keep up your prescribed medication schedule and stay hydrated.",
    "RISING_DRIFT": "Your readings show a steady upward drift. Rest quietly for 10 minutes, avoid caffeine/sodium, and re-measure.",
    "ERRATIC_VARIABILITY": "Readings show notable variability. Ensure the cuff sits snugly at heart level while seated with feet flat.",
    "ELEVATED_SUSTAINED": "Sustained elevated blood pressure detected. Take your prescribed medication on time and log any symptoms in the app.",
    "ACUTE_CRISIS": "URGENT: Hypertensive crisis threshold reached. Sit calmly, do not exert yourself—your specialist and hospital are being alerted.",
}


async def generate_patient_tip(
    systolic: int, diastolic: int, heart_rate: int, stage: str, trend_label: str
) -> str:
    """
    Generate a concise patient tip using either a local Small Language Model (Ollama)
    or deterministic clinical guidance fallback.
    """
    if settings.slm_provider.lower() == "ollama":
        prompt = (
            f"You are a concise hypertension care assistant. Patient reading: {systolic}/{diastolic} mmHg, "
            f"HR {heart_rate} bpm, Stage: {stage}, Trend: {trend_label}. "
            "Give one calm, actionable 1-sentence tip (max 25 words)."
        )
        try:
            async with httpx.AsyncClient(timeout=3.5) as client:
                resp = await client.post(
                    f"{settings.ollama_base_url}/api/generate",
                    json={"model": settings.ollama_model, "prompt": prompt, "stream": False},
                )
                if resp.status_code == 200:
                    text = resp.json().get("response", "").strip()
                    if text:
                        return text
        except Exception:
            pass

    return FALLBACK_TIPS.get(trend_label, FALLBACK_TIPS["STABLE"])
