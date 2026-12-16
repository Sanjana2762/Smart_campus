"""Settings, repair teams, problem types and campus blocks.
Edit this file to match your college."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_env():
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_env()

ALLOWED_DOMAIN = (os.environ.get("ALLOWED_DOMAIN") or "sigc.edu").lower().lstrip("@")
DATA_DIR = Path(os.environ.get("DATA_DIR") or BASE_DIR / "instance")
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "campus.db"

SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT") or 587)
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")

# First admin account (the password must be changed at first login)
ADMIN_EMAIL = f"admin@{ALLOWED_DOMAIN}"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD") or "Admin@123"


def _t(en, ta):
    return {"en": en, "ta": ta}


# Each team gets its own complaints automatically.
SECTORS = {
    "electrical": {
        "name": _t("Electrical", "மின்சாரப் பிரிவு"),
        "types": {
            "fan": _t("Fan not working", "மின்விசிறி இயங்கவில்லை"),
            "light": _t("Light not working", "விளக்கு எரியவில்லை"),
            "switch": _t("Switch or socket damaged", "சுவிட்ச் அல்லது சாக்கெட் பழுது"),
            "panel": _t("Electrical panel fault", "மின் பலகை (பேனல்) பழுது"),
            "power": _t("No power supply", "மின்சாரம் இல்லை"),
            "ac": _t("Air conditioner fault", "குளிர்சாதனக் கருவி பழுது"),
            "other": _t("Other electrical problem", "பிற மின்சாரப் பிரச்சனை"),
        },
        "keywords": ["fan", "light", "switch", "socket", "power", "current", "wire", "electric", "shock", "bulb"],
    },
    "plumbing": {
        "name": _t("Plumbing and water", "குழாய் மற்றும் குடிநீர் பிரிவு"),
        "types": {
            "no_water": _t("No water supply", "தண்ணீர் வரவில்லை"),
            "drinking": _t("Drinking water problem", "குடிநீர் பிரச்சனை"),
            "leak": _t("Water leakage", "தண்ணீர் கசிவு"),
            "tap": _t("Broken tap or pipe", "குழாய் அல்லது பைப் உடைந்துள்ளது"),
            "drain": _t("Blocked drain", "வடிகால் அடைப்பு"),
            "toilet": _t("Toilet flush problem", "கழிப்பறை ஃப்ளஷ் பழுது"),
            "other": _t("Other water problem", "பிற தண்ணீர் பிரச்சனை"),
        },
        "keywords": ["water", "leak", "tap", "pipe", "drain", "flush", "plumb"],
    },
    "it": {
        "name": _t("IT support", "கணினி தொழில்நுட்பப் பிரிவு"),
        "types": {
            "smart_panel": _t("Smart panel not working", "ஸ்மார்ட் பேனல் இயங்கவில்லை"),
            "projector": _t("Projector fault", "ப்ரொஜெக்டர் பழுது"),
            "computer": _t("Computer not working", "கணினி இயங்கவில்லை"),
            "network": _t("Wi-Fi or internet down", "வைஃபை / இணையம் இல்லை"),
            "printer": _t("Printer fault", "அச்சுப்பொறி பழுது"),
            "other": _t("Other IT problem", "பிற கணினிப் பிரச்சனை"),
        },
        "keywords": ["computer", "wifi", "wi-fi", "internet", "network", "projector", "printer", "software", "smart board"],
    },
    "civil": {
        "name": _t("Civil and carpentry", "கட்டிடம் மற்றும் தச்சுப் பிரிவு"),
        "types": {
            "furniture": _t("Broken bench, desk or chair", "பெஞ்ச், மேசை அல்லது நாற்காலி உடைந்துள்ளது"),
            "door": _t("Door or window damaged", "கதவு அல்லது ஜன்னல் சேதம்"),
            "wall": _t("Wall, floor or ceiling damaged", "சுவர், தரை அல்லது கூரை சேதம்"),
            "board": _t("Blackboard or whiteboard damaged", "கரும்பலகை / வெண்பலகை சேதம்"),
            "other": _t("Other building problem", "பிற கட்டிடப் பிரச்சனை"),
        },
        "keywords": ["bench", "desk", "chair", "door", "window", "wall", "ceiling", "floor", "board"],
    },
    "housekeeping": {
        "name": _t("Housekeeping", "துப்புரவுப் பிரிவு"),
        "types": {
            "cleaning": _t("Area not cleaned", "இடம் சுத்தம் செய்யப்படவில்லை"),
            "garbage": _t("Garbage not removed", "குப்பை அகற்றப்படவில்லை"),
            "washroom": _t("Washroom is dirty", "கழிவறை அசுத்தமாக உள்ளது"),
            "pest": _t("Insects or animals", "பூச்சி அல்லது விலங்குத் தொல்லை"),
            "other": _t("Other cleaning problem", "பிற துப்புரவுப் பிரச்சனை"),
        },
        "keywords": ["clean", "garbage", "waste", "dirty", "smell", "insect", "snake", "dog", "monkey"],
    },
    "general": {
        "name": _t("General office", "பொது அலுவலகம்"),
        "types": {
            "security": _t("Safety or security concern", "பாதுகாப்புப் பிரச்சனை"),
            "transport": _t("College transport problem", "கல்லூரிப் போக்குவரத்துப் பிரச்சனை"),
            "other": _t("Something else", "மற்றவை"),
        },
        "keywords": [],
    },
}

BLOCKS = {
    "main": _t("Main block", "முதன்மைக் கட்டிடம்"),
    "science": _t("Science block", "அறிவியல் கட்டிடம்"),
    "arts": _t("Arts block", "கலைக் கட்டிடம்"),
    "lab": _t("Computer and science labs", "ஆய்வகங்கள்"),
    "library": _t("Library", "நூலகம்"),
    "office": _t("Administrative office", "நிர்வாக அலுவலகம்"),
    "hostel": _t("Hostel", "விடுதி"),
    "canteen": _t("Canteen", "உணவகம்"),
    "grounds": _t("Grounds and open areas", "மைதானம் மற்றும் திறந்தவெளி"),
}

PRIORITIES = ["Normal", "Urgent"]
STATUSES = ["Submitted", "In Progress", "Work Done", "Resolved", "Rejected"]
CLOSED = ("Resolved", "Rejected")
