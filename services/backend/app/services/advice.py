"""
Clinician-approved static advice library (RPT Section 7).
Never instructs a patient to change or stop medication.
"""

APPROVED_ADVICE = {
    "en": {
        "NORMAL": "Your blood pressure is within your target range. Continue your prescribed routine and rest well.",
        "LOW_BP": "Your reading is low. Sit or lie down safely, drink water, and re-check in 10 minutes. Contact your clinic if you feel dizzy.",
        "ADVISORY": "Your blood pressure is mildly elevated. Sit quietly for 10 minutes with feet flat and take a repeat reading.",
        "URGENT": "Your reading is high. Rest quietly now and confirm whether you feel OK or need help. Your clinician has been notified.",
        "EMERGENCY": "Emergency blood pressure level detected. Rest immediately and do not exert yourself. Alerts have been sent to your doctor and nearby facility.",
        "BAD_FIT": "Measurement error or movement detected. Check cuff fit at heart level, sit still for 2 minutes, and re-measure.",
    },
    "ha": {
        "NORMAL": "Matsin jinin ku yana cikin kyakkyawan yanayi. Ku ci gaba da bin shawarar likita.",
        "LOW_BP": "Matsin jinin ku ya sauka. Ku zauna ko ku kwanta a hankali, ku sha ruwa, sannan ku sake aunawa.",
        "ADVISORY": "Matsin jinin ku ya dan tashi. Ku huta na minti 10 a zaune sannan ku sake aunawa.",
        "URGENT": "Matsin jinin ku ya hau sosai. Ku zauna ku huta, an sanar da likitan ku.",
        "EMERGENCY": "Gaggawa: Matsin jinin ku ya yi yawa sosai. Ku huta nan take, an aika sakon gaggawa zuwa asibiti.",
        "BAD_FIT": "Kuskuren aunawa: Ku gyara daurin na'urar a hannu, ku zauna shiru, sannan ku sake aunawa.",
    },
    "pcm": {
        "NORMAL": "Your BP dey normal range. Continue your normal routine as doctor talk.",
        "LOW_BP": "Your BP don low. Sidon or lie down small, drink water, and check am again after 10 minutes.",
        "ADVISORY": "Your BP don rise small. Rest quiet for 10 minutes, put leg for ground, then check am again.",
        "URGENT": "Your BP high well-well. Rest now and press whether you dey okay or need help. We don alert your doctor.",
        "EMERGENCY": "Emergency BP! No do any hard work, rest now. We don send alert go your doctor and hospital.",
        "BAD_FIT": "Machine no read am well. Check how the cuff tie for your arm, sit steady, and try again.",
    },
}


def get_approved_advice(tier: str, language: str = "en", beep_code: str = "") -> str:
    lang = language if language in APPROVED_ADVICE else "en"
    key = "BAD_FIT" if beep_code == "BAD_FIT" else tier
    return APPROVED_ADVICE[lang].get(key, APPROVED_ADVICE["en"]["NORMAL"])
