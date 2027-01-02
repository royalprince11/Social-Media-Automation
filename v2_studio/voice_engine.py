"""
V2 Voice & Sound Engine (V7.3 — Single-Shot 10x Quota Saver + Multi-Key Rotation):
- Primary (when credits available): Sarvam Bulbul v3 beat-by-beat.
- Free Studio Engine (Zero Edge-TTS): Single-Shot Gemini Neural TTS (1 API call per Short instead of 10!)
  with Acoustic Silence-Valley Beat Alignment & automatic 2-chunk safety fallback + Multi-Key rotation.
- Exact word-level captions locked to clean Roman Hinglish script (ZERO Whisper spelling corruption!).
- 110 BPM Documentary BGM + Dynamic Voice-Ducking + Archetype-Synced Micro-SFX + -16 LUFS master.
"""
from __future__ import annotations

import base64
import math
import os
import re
import shutil
import subprocess
import time as _tts_time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np

from v2_studio.gemini_keys import get_gemini_keys, mark_key_exhausted

SAMPLE_RATE = 44100

_SARVAM_TTS_OUT_OF_CREDITS = False
_GEMINI_TTS_MODELS = (
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-flash-preview-tts",
    "gemini-2.5-pro-preview-tts",
)
_EXHAUSTED_TTS_PAIRS: set[Tuple[str, str]] = set()
_SPEAKER_TO_GEMINI_VOICE = {
    "shubh": "Fenrir",
    "aditya": "Fenrir",
    "rahul": "Puck",
    "ritu": "Kore",
    "priya": "Aoede",
}

_HI_UNITS = (
    "शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ",
    "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस",
    "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस",
    "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस",
    "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास",
    "पचास", "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ",
    "साठ", "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर",
    "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उनासी",
    "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी",
    "नब्बे", "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे",
    "सौ",
)

_TTS_ABBREV_MAP: Tuple[Tuple[str, str, bool], ...] = (
    # (pattern, replacement, case_sensitive)
    ("ISRO", "इसरो", False),
    ("DRDO", "डी आर डी ओ", False),
    ("SEBI", "सेबी", False),
    ("NASA", "नासा", False),
    ("NATO", "नाटो", False),
    ("BRICS", "ब्रिक्स", False),
    ("RBI", "आर बी आई", False),
    ("EMI", "ई एम आई", False),
    ("SDF", "एस डी एफ", False),
    ("MSF", "एम एस एफ", False),
    ("CRR", "सी आर आर", False),
    ("SLR", "एस एल आर", False),
    ("MPC", "एम पी सी", False),
    ("GDP", "जी डी पी", False),
    ("UPI", "यू पी आई", False),
    ("IPO", "आई पी ओ", False),
    ("GST", "जी एस टी", False),
    ("CBI", "सी बी आई", False),
    ("FIR", "एफ आई आर", False),
    ("IMF", "आई एम एफ", False),
    ("WHO", "डब्ल्यू एच ओ", False),
    ("CEO", "सी ई ओ", False),
    ("CFO", "सी एफ ओ", False),
    ("GPU", "जी पी यू", False),
    ("CPU", "सी पी यू", False),
    ("API", "ए पी आई", False),
    ("LTCG", "एल टी सी जी", False),
    ("FII", "एफ आई आई", False),
    ("FPI", "एफ पी आई", False),
    ("DII", "डी आई आई", False),
    ("LIC", "एल आई सी", False),
    ("SBI", "एस बी आई", False),
    ("HDFC", "एच डी एफ सी", False),
    ("ICICI", "आई सी आई सी आई", False),
    ("BSE", "बी एस ई", False),
    ("NSE", "एन एस ई", False),
    ("BCCI", "बी सी सी आई", False),
    ("IPL", "आई पी एल", False),
    ("ICC", "आई सी सी", False),
    ("FIFA", "फीफा", False),
    ("TCS", "टी सी एस", False),
    ("EPFO", "ई पी एफ ओ", False),
    ("NPCI", "एन पी सी आई", False),
    ("DGCA", "डी जी सी ए", False),
    ("TRAI", "ट्राई", False),
    ("MeitY", "माइटी", False),
    ("USA", "यू एस ए", False),
    ("UAE", "यू ए ई", False),
    ("UK", "यू के", True),
    ("EV", "ई वी", True),
    ("AI", "ए आई", True),
    ("US", "यू एस", True),
    ("UN", "यू एन", True),
    ("ED", "ई डी", True),
    ("IT", "आई टी", True),
    ("PM", "पी एम", True),
    ("CM", "सी एम", True),
    ("MP", "एम पी", True),
    ("UP", "यू पी", True),
    ("G20", "जी ट्वेंटी", False),
    ("G7", "जी सेवन", False),
    ("5G", "फाइव जी", False),
    ("4G", "फोर जी", False),
)

_EN_PHRASES_TO_HI: Tuple[Tuple[str, str], ...] = (
    ("silicon valley", "सिलिकॉन वैली"),
    ("supreme court", "सुप्रीम कोर्ट"),
    ("high court", "हाई कोर्ट"),
    ("reserve bank", "रिज़र्व बैंक"),
    ("world cup", "वर्ल्ड कप"),
    ("new york", "न्यू यॉर्क"),
    ("new delhi", "नई दिल्ली"),
    ("artificial intelligence", "आर्टिफिशियल इंटेलिजेंस"),
    ("machine learning", "मशीन लर्निंग"),
    ("data center", "डेटा सेंटर"),
    ("stock market", "स्टॉक मार्केट"),
    ("share market", "शेयर मार्केट"),
    ("interest rate", "इंटरेस्ट रेट"),
    ("repo rate", "रेपो रेट"),
    ("electric vehicle", "इलेक्ट्रिक व्हीकल"),
    ("social media", "सोशल मीडिया"),
    ("real estate", "रियल एस्टेट"),
    ("prime minister", "प्राइम मिनिस्टर"),
    ("finance minister", "फाइनेंस मिनिस्टर"),
    ("air india", "एयर इंडिया"),
    ("vande bharat", "वंदे भारत"),
    ("make in india", "मेक इन इंडिया"),
    ("digital india", "डिजिटल इंडिया"),
    ("black hole", "ब्लैक होल"),
    ("james webb", "जेम्स वेब"),
    ("elizabeth holmes", "एलिज़ाबेथ होम्स"),
    ("quantum computer", "क्वांटम कंप्यूटर"),
    ("quantum computers", "क्वांटम कंप्यूटर्स"),
)

_EN_TO_HI_WORDS: Dict[str, str] = {
    "silicon": "सिलिकॉन", "valley": "वैली", "elizabeth": "एलिज़ाबेथ", "holmes": "होम्स",
    "theranos": "थेरानोस", "quantum": "क्वांटम", "computer": "कंप्यूटर", "computers": "कंप्यूटर्स",
    "computing": "कंप्यूटिंग", "iphone": "आईफोन", "apple": "ऐपल", "google": "गूगल",
    "youtube": "यूट्यूब", "meta": "मेटा", "amazon": "अमेज़न", "microsoft": "माइक्रोसॉफ्ट",
    "nvidia": "एनवीडिया", "tesla": "टेस्ला", "openai": "ओपन ए आई", "anthropic": "एंथ्रोपिक",
    "gemini": "जेमिनी", "spacex": "स्पेस एक्स", "startup": "स्टार्टअप", "startups": "स्टार्टअप्स",
    "supreme": "सुप्रीम", "court": "कोर्ट", "bank": "बैंक", "banks": "बैंक्स", "banking": "बैंकिंग",
    "india": "इंडिया", "indian": "इंडियन", "bharat": "भारत", "mumbai": "मुंबई", "delhi": "दिल्ली",
    "bengaluru": "बेंगलुरु", "bangalore": "बेंगलुरु", "hyderabad": "हैदराबाद", "chennai": "चेन्नई",
    "kolkata": "कोलकाता", "pune": "पुणे", "gujarat": "गुजरात", "ahmedabad": "अहमदाबाद",
    "market": "मार्केट", "markets": "मार्केट्स", "share": "शेयर", "shares": "शेयर्स",
    "stock": "स्टॉक", "stocks": "स्टॉक्स", "sensex": "सेंसेक्स", "nifty": "निफ्टी",
    "price": "प्राइस", "prices": "प्राइसेज़", "rate": "रेट", "rates": "रेट्स",
    "repo": "रेपो", "cut": "कट", "hike": "हाइक", "inflation": "इन्फ्लेशन",
    "economy": "इकॉनमी", "economic": "इकॉनमिक", "budget": "बजट", "tax": "टैक्स",
    "taxes": "टैक्सेज़", "loan": "लोन", "loans": "लोन्स", "tariff": "टैरिफ", "tariffs": "टैरिफ्स",
    "billion": "बिलियन", "million": "मिलियन", "trillion": "ट्रिलियन", "crore": "करोड़",
    "lakh": "लाख", "rupee": "रुपये", "rupees": "रुपये", "dollar": "डॉलर", "dollars": "डॉलर",
    "percent": "प्रतिशत", "point": "पॉइंट", "points": "पॉइंट्स", "bps": "बेसिस पॉइंट्स",
    "data": "डेटा", "tech": "टेक", "technology": "टेक्नोलॉजी", "chip": "चिप", "chips": "चिप्स",
    "semiconductor": "सेमीकंडक्टर", "software": "सॉफ्टवेयर", "hardware": "हार्डवेयर",
    "internet": "इंटरनेट", "online": "ऑनलाइन", "digital": "डिजिटल", "app": "ऐप", "apps": "ऐप्स",
    "payment": "पेमेंट", "payments": "पेमेंट्स", "paytm": "पेटीएम", "rupay": "रूपे",
    "aadhaar": "आधार", "fastag": "फास्टैग", "cyber": "साइबर", "hack": "हैक", "hacker": "हैकर्स",
    "scam": "स्कैम", "fraud": "फ्रॉड", "crime": "क्राइम", "police": "पुलिस",
    "government": "गवर्नमेंट", "govt": "सरकार", "parliament": "संसद", "minister": "मिनिस्टर",
    "policy": "पॉलिसी", "rule": "रूल", "rules": "रूल्स", "bill": "बिल", "act": "ऐक्ट",
    "ban": "बैन", "fine": "फाइन", "probe": "जाँच", "verdict": "फैसला", "report": "रिपोर्ट",
    "news": "न्यूज़", "breaking": "ब्रेकिंग", "update": "अपडेट", "live": "लाइव",
    "alert": "अलर्ट", "world": "वर्ल्ड", "global": "ग्लोबल", "system": "सिस्टम",
    "systems": "सिस्टम्स", "network": "नेटवर्क", "server": "सर्वर", "cloud": "क्लाउड",
    "model": "मॉडल", "robot": "रोबोट", "robots": "रोबोट्स", "drone": "ड्रोन", "drones": "ड्रोन्स",
    "missile": "मिसाइल", "rocket": "रॉकेट", "satellite": "सैटेलाइट", "space": "स्पेस",
    "orbit": "ऑर्बिट", "mission": "मिशन", "launch": "लॉन्च", "record": "रिकॉर्ड",
    "cricket": "क्रिकेट", "match": "मैच", "final": "फाइनल", "player": "प्लेयर", "team": "टीम",
    "score": "स्कोर", "stadium": "स्टेडियम", "company": "कंपनी", "companies": "कंपनियाँ",
    "founder": "फाउंडर", "investor": "इन्वेस्टर", "investors": "इन्वेस्टर्स", "deal": "डील",
    "funding": "फंडिंग", "profit": "प्रॉफिट", "loss": "लॉस", "revenue": "रेवेन्यू",
    "energy": "एनर्जी", "solar": "सोलर", "power": "पावर", "grid": "ग्रिड", "oil": "ऑयल",
    "petrol": "पेट्रोल", "diesel": "डीज़ल", "battery": "बैटरी", "lithium": "लिथियम",
    "train": "ट्रेन", "metro": "मेट्रो", "railway": "रेलवे", "railways": "रेलवे",
    "airport": "एयरपोर्ट", "flight": "फ्लाइट", "airline": "एयरलाइन", "indigo": "इंडिगो",
    "highway": "हाईवे", "expressway": "एक्सप्रेसवे", "port": "पोर्ट", "export": "एक्सपोर्ट",
    "import": "इम्पोर्ट", "tata": "टाटा", "reliance": "रिलायंस", "jio": "जियो",
    "airtel": "एयरटेल", "infosys": "इंफोसिस", "swiggy": "स्विगी", "zomato": "ज़ोमैटो",
    "zepto": "ज़ेप्टो", "flipkart": "फ्लिपकार्ट", "adani": "अडानी", "ambani": "अंबानी",
    "china": "चाइना", "america": "अमेरिका", "russia": "रूस", "pakistan": "पाकिस्तान",
    "bangladesh": "बांग्लादेश", "japan": "जापान", "europe": "यूरोप", "finland": "फिनलैंड",
    "helsinki": "हेलसिंकी", "london": "लंदन", "california": "कैलिफोर्निया",
    "health": "हेल्थ", "brain": "ब्रेन", "heart": "हार्ट", "sleep": "स्लीप",
    "blood": "ब्लड", "drop": "ड्रॉप", "test": "टेस्ट", "lab": "लैब", "doctor": "डॉक्टर",
    "hospital": "हॉस्पिटल", "cancer": "कैंसर", "vaccine": "वैक्सीन", "virus": "वायरस",
    "science": "साइंस", "scientist": "साइंटिस्ट", "research": "रिसर्च",
    "secret": "सीक्रेट", "truth": "ट्रुथ", "fact": "फैक्ट", "facts": "फैक्ट्स",
    "story": "स्टोरी", "video": "वीडियो", "phone": "फोन", "smartphone": "स्मार्टफोन",
    "mobile": "मोबाइल", "laptop": "लैपटॉप", "user": "यूज़र", "users": "यूज़र्स",
    "growth": "ग्रोथ", "crash": "क्रैश", "boom": "बूम", "rally": "रैली", "index": "इंडेक्स",
    "risk": "रिस्क", "trap": "ट्रैप", "game": "गेम", "plan": "प्लान", "future": "फ्यूचर",
    "odds": "ऑड्स", "vs": "वर्सेज़", "fy": "एफ वाई", "q1": "क्वार्टर एक", "q2": "क्वार्टर दो",
    "q3": "क्वार्टर तीन", "q4": "क्वार्टर चार", "day": "डे", "month": "मंथ", "year": "ईयर",
    "time": "टाइम", "first": "फर्स्ट", "second": "सेकंड", "biggest": "सबसे बड़ा",
    "new": "नया", "top": "टॉप", "super": "सुपर", "mega": "मेगा", "ultra": "अल्ट्रा",
    "smart": "स्मार्ट", "fast": "फास्ट", "free": "फ्री", "gold": "गोल्ड", "silver": "सिल्वर",
    "bitcoin": "बिटकॉइन", "crypto": "क्रिप्टो", "green": "ग्रीन", "clean": "क्लीन",
    "defence": "डिफेंस", "defense": "डिफेंस", "navy": "नेवी", "army": "आर्मी",
    "radar": "रडार", "nuclear": "न्यूक्लियर", "security": "सिक्योरिटी", "border": "बॉर्डर",
    "trade": "ट्रेड", "war": "वॉर", "crisis": "क्राइसिस", "shock": "शॉक", "warning": "वॉर्निंग",
    "millionaire": "मिलियनेयर", "billionaire": "बिलेनियर", "unicorn": "यूनिकॉर्न",
    "economy": "इकॉनमी", "retail": "रिटेल", "consumer": "कस्टमर", "signal": "सिग्नल",
    "account": "अकाउंट", "card": "कार्ड", "credit": "क्रेडिट", "debit": "डेबिट",
    "wallet": "वॉलेट", "cash": "कैश", "upi": "यू पी आई", "emi": "ई एम आई",
}

_LATIN_DIGRAPHS: Tuple[Tuple[str, str], ...] = (
    ("tion", "शन"), ("sion", "ज़न"), ("sh", "श"), ("ch", "च"), ("th", "थ"),
    ("ph", "फ"), ("kh", "ख"), ("gh", "घ"), ("bh", "भ"), ("dh", "ध"),
    ("ee", "ई"), ("oo", "ऊ"), ("ou", "ाउ"), ("ai", "ऐ"), ("ay", "ए"),
    ("ea", "ई"), ("ie", "ई"), ("qu", "क्व"), ("ck", "क"), ("ng", "ंग"),
)
_LATIN_CONS = {
    "b": "ब", "c": "क", "d": "ड", "f": "फ", "g": "ग", "h": "ह", "j": "ज", "k": "क",
    "l": "ल", "m": "म", "n": "न", "p": "प", "q": "क", "r": "र", "s": "स", "t": "ट",
    "v": "व", "w": "व", "x": "क्स", "y": "य", "z": "ज़",
}
_LATIN_VOWELS_MATRA = {"a": "ा", "e": "े", "i": "ि", "o": "ो", "u": "ु"}
_LATIN_VOWELS_INDEP = {"a": "अ", "e": "ए", "i": "इ", "o": "ओ", "u": "उ"}


def _latin_word_to_devanagari(word: str) -> str:
    """Clean phonetic fallback transliterator so zero Latin words remain inside Gemini TTS input."""
    low = word.lower()
    if low in _EN_TO_HI_WORDS:
        return _EN_TO_HI_WORDS[low]
    # Short all-caps acronym spell-out (e.g. "NRIs", "BHEL", "ONGC")
    if word.isupper() and 2 <= len(word) <= 4:
        letter_hi = {
            "A": "ए", "B": "बी", "C": "सी", "D": "डी", "E": "ई", "F": "एफ", "G": "जी",
            "H": "एच", "I": "आई", "J": "जे", "K": "के", "L": "एल", "M": "एम", "N": "एन",
            "O": "ओ", "P": "पी", "Q": "क्यू", "R": "आर", "S": "एस", "T": "टी", "U": "यू",
            "V": "वी", "W": "डब्ल्यू", "X": "एक्स", "Y": "वाई", "Z": "ज़ेड",
        }
        return " ".join(letter_hi.get(ch, ch) for ch in word)
    out = []
    i = 0
    n = len(low)
    prev_cons = False
    while i < n:
        matched = False
        for dg, rep in _LATIN_DIGRAPHS:
            if low.startswith(dg, i):
                if rep in ("ाउ", "ई", "ऊ", "ऐ", "ए") and prev_cons:
                    matra_dg = {"ई": "ी", "ऊ": "ू", "ऐ": "ै", "ए": "े", "ाउ": "ाउ"}
                    out.append(matra_dg.get(rep, rep))
                    prev_cons = False
                else:
                    out.append(rep)
                    prev_cons = rep not in ("ाउ", "ई", "ऊ", "ऐ", "ए", "शन", "ज़न")
                i += len(dg)
                matched = True
                break
        if matched:
            continue
        ch = low[i]
        if ch in _LATIN_CONS:
            out.append(_LATIN_CONS[ch])
            prev_cons = True
        elif ch in _LATIN_VOWELS_INDEP:
            if prev_cons:
                if ch != "a" or i == n - 1:
                    out.append(_LATIN_VOWELS_MATRA[ch])
            else:
                out.append(_LATIN_VOWELS_INDEP[ch])
            prev_cons = False
        i += 1
    res = "".join(out).strip()
    return res if res else word


def _num_to_hindi_word(num_str: str) -> str:
    clean = str(num_str or "").strip().replace(",", "")
    if re.fullmatch(r"\d+", clean):
        val = int(clean)
        if 0 <= val <= 100:
            return _HI_UNITS[val]
    return clean


def _decimal_to_hindi_spoken(int_str: str, frac_str: str) -> str:
    """Speak decimals cleanly digit-by-digit: 5.25 -> पाँच पॉइंट दो पाँच; 6.00 -> छह; 5.50 -> पाँच पॉइंट पाँच."""
    ip = _num_to_hindi_word(int_str)
    trimmed = frac_str.rstrip("0")
    if not trimmed:
        return ip
    frac_words = " ".join(_HI_UNITS[int(ch)] for ch in trimmed if ch.isdigit())
    return f"{ip} पॉइंट {frac_words}"


def _ensure_devanagari_lead(text: str) -> str:
    """Guarantee first spoken token starts with Devanagari so Gemini TTS locks Indian Hindi accent."""
    t = str(text or "").strip()
    if not t:
        return ""
    m = re.match(r"[\s\"'“”‘’(\[]*([A-Za-z\u0900-\u097F0-9]+)", t)
    if m and not re.search(r"[\u0900-\u097F]", m.group(1)):
        return f"देखिए, {t}"
    return t


def normalize_tts_hindi(text: str) -> str:
    """
    Deterministic TTS-only spoken Hindi/Hinglish normalizer.
    Converts ratios, decimals, percentages, basis points, currency shorthand,
    possessives, abbreviations, and Latin words into natural spoken Devanagari.
    Never used on on-screen captions.
    """
    out = str(text or "").strip()
    if not out:
        return ""

    # 0. Normalize English possessives ('s / ’s) cleanly before transliteration
    out = re.sub(r"([A-Za-z0-9]+)(?:'s|’s)\b", r"\1 का", out)

    # 1. Currency shorthand: ₹30L / ₹30 lakh / ₹50Cr / ₹10K / ₹500
    def _inr_scale(m: re.Match[str]) -> str:
        raw_num = m.group(1).replace(",", "")
        num = _decimal_to_hindi_spoken(*raw_num.split(".", 1)) if "." in raw_num else _num_to_hindi_word(raw_num)
        unit_raw = m.group(2).lower()
        if unit_raw.startswith(("cr", "करोड")):
            unit = "करोड़"
        elif unit_raw.startswith(("l", "लाख")):
            unit = "लाख"
        elif unit_raw.startswith(("b", "बिलियन")):
            unit = "बिलियन"
        elif unit_raw.startswith(("m", "मिलियन")):
            unit = "मिलियन"
        else:
            unit = "हज़ार"
        return f"{num} {unit} रुपये"

    out = re.sub(
        r"(?:₹|Rs\.?|INR)\s*(\d[\d,]*(?:\.\d+)?)\s*(Cr|Crores?|cr|crores?|Lakhs?|lakhs?|L|Billion|billion|bn|Million|million|mn|K|k|करोड़|लाख)\b",
        _inr_scale,
        out,
    )
    out = re.sub(
        r"(?:₹|Rs\.?)\s*(\d[\d,]*(?:\.\d+)?)",
        lambda m: f"{_decimal_to_hindi_spoken(*m.group(1).replace(',', '').split('.', 1)) if '.' in m.group(1) else _num_to_hindi_word(m.group(1))} रुपये",
        out,
    )

    # 2. USD shorthand: $9B / $9 billion / $5M / $2T / $50K / $100
    def _usd_scale(m: re.Match[str]) -> str:
        raw_num = m.group(1).replace(",", "")
        num = _decimal_to_hindi_spoken(*raw_num.split(".", 1)) if "." in raw_num else _num_to_hindi_word(raw_num)
        unit_raw = m.group(2).lower()
        if unit_raw.startswith(("t", "ट्रिलियन")):
            unit = "ट्रिलियन"
        elif unit_raw.startswith(("b", "बिलियन")):
            unit = "बिलियन"
        elif unit_raw.startswith(("m", "मिलियन")):
            unit = "मिलियन"
        else:
            unit = "हज़ार"
        return f"{num} {unit} डॉलर"

    out = re.sub(
        r"\$\s*(\d[\d,]*(?:\.\d+)?)\s*(Trillion|trillion|T|Billion|billion|bn|B|Million|million|mn|M|K|k)\b",
        _usd_scale,
        out,
    )
    out = re.sub(
        r"\$\s*(\d[\d,]*(?:\.\d+)?)",
        lambda m: f"{_decimal_to_hindi_spoken(*m.group(1).replace(',', '').split('.', 1)) if '.' in m.group(1) else _num_to_hindi_word(m.group(1))} डॉलर",
        out,
    )

    # 3. Percentages with digit-by-digit decimals: 6.00% -> छह प्रतिशत, 5.50% -> पाँच पॉइंट पाँच प्रतिशत, 5.25% -> पाँच पॉइंट दो पाँच प्रतिशत
    def _pct_repl(m: re.Match[str]) -> str:
        raw = m.group(1)
        if "." in raw:
            a, b = raw.split(".", 1)
            return f"{_decimal_to_hindi_spoken(a, b)} प्रतिशत"
        return f"{_num_to_hindi_word(raw)} प्रतिशत"

    out = re.sub(r"(\d+(?:\.\d+)?)\s*%", _pct_repl, out)
    out = re.sub(
        r"\b(\d+(?:\.\d+)?)\s*bps?\b",
        lambda m: (
            f"{_decimal_to_hindi_spoken(*m.group(1).split('.', 1)) if '.' in m.group(1) else m.group(1)} "
            + ("बेसिस पॉइंट" if m.group(1) == "1" else "बेसिस पॉइंट्स")
        ),
        out,
        flags=re.I,
    )

    # 4. General standalone decimals (e.g. 5.25 -> पाँच पॉइंट दो पाँच), preserving versions like v1.2.3
    out = re.sub(
        r"(?<![A-Za-z0-9.])(\d{1,3})\.(\d{1,3})(?![.\d])",
        lambda m: _decimal_to_hindi_spoken(m.group(1), m.group(2)),
        out,
    )

    # 5. Ratios / odds / scores like 66-1 -> छियासठ से एक (skip dates like 12-05-2026 & FY 2024-25)
    def _ratio_repl(m: re.Match[str]) -> str:
        left, right = int(m.group(1)), int(m.group(2))
        if left <= 100 and right <= 100:
            return f"{_HI_UNITS[left]} से {_HI_UNITS[right]}"
        return m.group(0)

    out = re.sub(
        r"(?<![A-Za-z0-9/\-])(\d{1,2})\s*[-–]\s*(\d{1,2})(?![A-Za-z0-9/\-])",
        _ratio_repl,
        out,
    )

    # 6. Multi-word English phrases first (e.g., Silicon Valley -> सिलिकॉन वैली)
    for en_ph, hi_ph in _EN_PHRASES_TO_HI:
        out = re.sub(rf"\b{re.escape(en_ph)}\b", hi_ph, out, flags=re.I)

    # 7. Common acronyms -> natural spoken Devanagari
    for abbr, spoken, case_sens in _TTS_ABBREV_MAP:
        flags = 0 if case_sens else re.I
        out = re.sub(rf"\b{re.escape(abbr)}\b", spoken, out, flags=flags)

    # 8. Transliterate ALL remaining Latin words so Puck never flips into American English accent
    out = re.sub(r"\b[A-Za-z][A-Za-z\-']*\b", lambda m: _latin_word_to_devanagari(m.group(0)), out)

    # 9. Clean duplicate spaces while keeping natural pause markers (—, ..., commas)
    out = re.sub(r"[ \t]{2,}", " ", out).strip()
    return out


def resolve_gemini_voice_name(speaker: str = "", voice_override: str = "") -> str:
    """Resolve Gemini TTS prebuilt voiceName: explicit arg > GEMINI_TTS_VOICE env > speaker map > Fenrir."""
    explicit = str(voice_override or "").strip()
    if explicit:
        return explicit
    env_voice = (os.getenv("GEMINI_TTS_VOICE") or "").strip()
    if env_voice:
        return env_voice
    spk_key = str(speaker or "").strip().lower()
    return _SPEAKER_TO_GEMINI_VOICE.get(spk_key, "Fenrir")


_FEMALE_MOOD_TOKENS = ("urgent", "roundup", "emotional", "human", "heartwarming", "breaking_digest", "empathy")
_MALE_MOOD_TOKENS = ("dark", "dramatic", "tech", "science", "crime", "mystery", "geopolitics", "finance", "explainer")


def resolve_voice_persona(
    mood: str = "",
    format_id: str = "",
    persona: str = "auto",
) -> Dict[str, str]:
    """Select dual-persona narrator voice for v16 continuous paragraphs.

    - `female` (urgent roundups / emotional stories) -> `Kore` / `Aoede`
    - `male` (dark / dramatic / tech / science / crime) -> `Fenrir` / `Puck`
    """
    p_req = str(persona or "auto").strip().lower()
    m_low = str(mood or "").strip().lower()
    f_low = str(format_id or "").strip().lower()

    if p_req in ("female", "f", "ritu", "priya", "kore", "aoede"):
        chosen = "female"
    elif p_req in ("male", "m", "shubh", "aditya", "rahul", "fenrir", "puck"):
        chosen = "male"
    elif any(tok in m_low for tok in _FEMALE_MOOD_TOKENS):
        chosen = "female"
    elif any(tok in m_low for tok in _MALE_MOOD_TOKENS) or f_low == "format_c_tech":
        chosen = "male"
    else:
        chosen = "male"

    if chosen == "female":
        g_voice = "Aoede" if ("emotional" in m_low or "human" in m_low or "empathy" in m_low) else "Kore"
        return {
            "persona": "female",
            "speaker": "priya" if g_voice == "Aoede" else "ritu",
            "gemini_voice": g_voice,
            "edge_voice": "en-IN-NeerjaNeural",
            "style_prompt": (
                "Speak warm, sharp, conversational Indian Hinglish like a top newsroom storyteller. "
                "Keep natural breathing pauses and crisp emotional emphasis; avoid flat news-bulletin monotone."
            ),
        }
    g_voice = "Puck" if ("tech" in m_low or "science" in m_low or f_low == "format_c_tech") else "Fenrir"
    return {
        "persona": "male",
        "speaker": "rahul" if g_voice == "Puck" else "shubh",
        "gemini_voice": g_voice,
        "edge_voice": "hi-IN-MadhurNeural",
        "style_prompt": (
            "Speak grounded, intense, conversational Indian Hinglish like a documentary narrator. "
            "Vary pace naturally across short punches and explanations; avoid robotic textbook monotone."
        ),
    }


def build_continuous_paragraphs(beats: List[Dict[str, Any]], max_paragraphs: int = 4) -> List[str]:
    """Merge beat scripts into 3-4 flowing narrative paragraphs (avoids choppy 12+ clip TTS seams)."""
    lines: List[str] = []
    for b in beats or []:
        if not isinstance(b, dict):
            continue
        raw = str(b.get("tts_devanagari") or b.get("narration") or b.get("caption_text") or "").strip()
        if not raw:
            continue
        if not raw.endswith(("।", "?", "!", ".")):
            raw += "।"
        lines.append(raw)
    if not lines:
        return []
    n_para = max(1, min(int(max_paragraphs or 4), 4, len(lines)))
    if len(lines) <= 3:
        return [" ".join(lines)]
    chunk_sz = max(1, math.ceil(len(lines) / float(n_para)))
    return [" ".join(lines[i : i + chunk_sz]) for i in range(0, len(lines), chunk_sz)][:4]


def extract_whisper_word_timestamps(audio_path: Path, *, model_size: str = "tiny") -> List[Dict[str, Any]]:
    """Fail-soft word-timestamp alignment using existing `faster-whisper` install (returns [] if absent)."""
    ap = Path(audio_path)
    if not ap.is_file():
        return []
    try:
        from faster_whisper import WhisperModel

        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(ap), word_timestamps=True, language="hi")
        words: List[Dict[str, Any]] = []
        for seg in segments:
            for w in getattr(seg, "words", None) or []:
                txt = str(getattr(w, "word", "") or "").strip()
                if txt:
                    words.append({
                        "word": txt,
                        "start": round(float(getattr(w, "start", 0.0)), 3),
                        "end": round(float(getattr(w, "end", 0.0)), 3),
                    })
        return words
    except Exception:
        return []


def _synthesize_modal_voice(
    text: str,
    *,
    env: Optional[Dict[str, str]] = None,
    ref_audio_b64: str = "",
    ref_text: str = "",
    timeout: float = 25.0,
) -> Optional[Tuple[bytes, str, str]]:
    """Optional fail-soft fallback to `MODAL_VOICE_URL` (`cloud/modal_voice.py`). NEVER deploys Modal."""
    e = os.environ if env is None else env
    modal_url = str(e.get("MODAL_VOICE_URL") or "").strip()
    if not modal_url or not modal_url.startswith("https://"):
        return None
    if not str(text or "").strip() or not str(ref_audio_b64 or "").strip():
        return None
    try:
        with httpx.Client(timeout=timeout) as cli:
            r = cli.post(
                modal_url,
                json={"text": text[:1600], "ref_audio_b64": ref_audio_b64, "ref_text": ref_text[:400]},
            )
            if r.status_code != 200:
                return None
            data = r.json() if r.content else {}
            b64 = str(data.get("audio_b64") or "").strip()
            if not b64:
                return None
            raw = base64.b64decode(b64)
            if len(raw) > 2000:
                return raw, "audio/wav", "modal_indicf5"
    except Exception:
        return None
    return None


def find_ffmpeg() -> str:
    for cand in (
        os.getenv("FFMPEG_BIN"),
        shutil.which("ffmpeg"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    ):
        if cand and Path(cand).is_file():
            return str(cand)
    return "ffmpeg"


def _wav_bytes_to_pcm44k(raw_wav: bytes, tmp_dir: Path, idx: int) -> np.ndarray:
    ff = find_ffmpeg()
    in_p = tmp_dir / f"raw_beat_{idx}.wav"
    in_p.write_bytes(raw_wav)
    res = subprocess.run(
        [ff, "-y", "-i", str(in_p), "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
        capture_output=True,
    )
    in_p.unlink(missing_ok=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"FFmpeg decode failed on beat {idx}: {res.stderr.decode(errors='ignore')[:180]}")
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def _audio_bytes_to_pcm44k(raw_bytes: bytes, mime: str, tmp_dir: Path, idx: int, atempo: float = 1.0) -> np.ndarray:
    ff = find_ffmpeg()
    m_low = str(mime or "").lower()
    is_raw_pcm = ("l16" in m_low) or ("pcm" in m_low and "wav" not in m_low)
    ext = ".pcm" if is_raw_pcm else (".mp3" if "mpeg" in m_low or "mp3" in m_low else ".wav")
    in_p = tmp_dir / f"raw_beat_{idx}{ext}"
    in_p.write_bytes(raw_bytes)

    cmd = [ff, "-y"]
    if is_raw_pcm:
        rm = re.search(r"rate=(\d+)", m_low)
        in_rate = rm.group(1) if rm else "24000"
        cmd += ["-f", "s16le", "-ar", in_rate, "-ac", "1"]
    cmd += ["-i", str(in_p)]
    if 1.01 <= atempo <= 1.5:
        cmd += ["-af", f"atempo={atempo:.2f}"]
    cmd += ["-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"]

    res = subprocess.run(cmd, capture_output=True)
    in_p.unlink(missing_ok=True)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"FFmpeg decode failed on chunk {idx}: {res.stderr.decode(errors='ignore')[:180]}")
    return np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def _apply_edge_crossfade(samples: np.ndarray, fade_ms: int = 20) -> np.ndarray:
    """Apply smooth cosine fade-in/out at clip edges to eliminate clicks and micro-chops."""
    if samples.size < 200 or fade_ms <= 0:
        return samples
    n_fade = min(samples.size // 4, int(SAMPLE_RATE * (fade_ms / 1000.0)))
    if n_fade < 8:
        return samples
    out = samples.copy()
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, n_fade, dtype=np.float32))
    out[:n_fade] *= ramp
    out[-n_fade:] *= ramp[::-1]
    return out


def _trim_silence(samples: np.ndarray, pad_ms: int = 145) -> np.ndarray:
    if samples.size < 400:
        return samples
    win = int(SAMPLE_RATE * 0.01)
    n_win = samples.size // win
    if n_win < 3:
        return samples
    blocks = samples[: n_win * win].reshape(n_win, win)
    rms = np.sqrt(np.mean(blocks ** 2, axis=1))
    thresh = max(0.008, float(np.max(rms)) * 0.032)
    active = np.where(rms > thresh)[0]
    if active.size == 0:
        return samples
    pad = int(SAMPLE_RATE * (pad_ms / 1000.0))
    start = max(0, int(active[0] * win) - pad)
    end = min(samples.size, int((active[-1] + 1) * win) + pad)
    return _apply_edge_crossfade(samples[start:end], fade_ms=22)


def _write_wav(path: Path, samples: np.ndarray) -> None:
    clipped = np.clip(samples, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _beat_speech_weight(beat: Dict[str, Any]) -> float:
    txt = str(beat.get("caption_text") or beat.get("tts_devanagari") or "").strip()
    clean = re.sub(r"[-\u2013\u2014/]+", " ", txt)
    toks = [t.strip(".,!?;:\"'()[]{}") for t in clean.split() if t.strip(".,!?;:\"'()[]{}")]
    if not toks:
        return 8.0
    return sum(max(2.2, len(t) * 0.85 + 1.2) for t in toks) + 3.0


def _align_single_shot_beats(
    pcm: np.ndarray,
    beats: List[Dict[str, Any]],
    offset_sec: float = 0.0,
) -> List[Tuple[float, float]]:
    """
    Map N beats onto a continuous single-shot voiceover waveform by snapping
    proportional speech-weight boundaries to the deepest nearby acoustic silence valley.
    """
    n = len(beats)
    total_dur = pcm.size / float(SAMPLE_RATE)
    if n == 0:
        return []
    if n == 1 or total_dur < 1.2:
        return [(offset_sec, offset_sec + total_dur)]

    weights = [_beat_speech_weight(b) for b in beats]
    tot_w = sum(weights) or 1.0

    # Compute 20ms smoothed RMS energy envelope
    win = int(SAMPLE_RATE * 0.02)
    n_win = max(1, pcm.size // win)
    blocks = pcm[: n_win * win].reshape(n_win, win)
    rms = np.sqrt(np.mean(blocks ** 2, axis=1))
    peak = max(0.02, float(np.percentile(rms, 95)))
    norm_rms = np.clip(rms / peak, 0.0, 1.5)
    # 3-frame local minimum smoothness (~60ms pause detection)
    sm_rms = np.convolve(norm_rms, np.ones(3, dtype=np.float32) / 3.0, mode="same")

    cuts: List[float] = [0.0]
    cum_w = 0.0
    min_beat_dur = min(1.15, (total_dur / float(n)) * 0.55)

    for i in range(n - 1):
        cum_w += weights[i]
        t_exp = total_dur * (cum_w / tot_w)
        win_rad = min(1.35, max(0.55, (total_dur / float(n)) * 0.42))

        lo_t = max(cuts[-1] + min_beat_dur, t_exp - win_rad)
        hi_t = min(total_dur - min_beat_dur * (n - 1 - i), t_exp + win_rad)
        if hi_t <= lo_t + 0.04:
            cuts.append(max(cuts[-1] + 0.3, min(total_dur - 0.3, t_exp)))
            continue

        lo_idx = max(0, int(lo_t / 0.02))
        hi_idx = min(n_win - 1, int(hi_t / 0.02))
        best_t = t_exp
        best_cost = 1e9
        for fi in range(lo_idx, hi_idx + 1):
            ft = (fi + 0.5) * 0.02
            dist_pen = 0.28 * (((ft - t_exp) / max(0.35, win_rad)) ** 2)
            # Strong reward for true quiet valleys (<0.08 energy)
            e_val = float(sm_rms[fi])
            cost = e_val + dist_pen
            if cost < best_cost:
                best_cost = cost
                best_t = ft
        cuts.append(best_t)

    cuts.append(total_dur)
    return [(offset_sec + cuts[i], offset_sec + cuts[i + 1]) for i in range(n)]


def _build_beat_captions(caption_text: str, start_sec: float, end_sec: float, fps: int = 30) -> List[Dict[str, Any]]:
    """Split actual spoken Hindi/Hinglish beat text into crisp 2-4 word pills synced across [start_sec, end_sec]."""
    clean = re.sub(r"[-\u2013\u2014/।|…]+", " ", str(caption_text or "")).strip()
    tokens = [t.strip(".,!?;:\"'()[]{}।|") for t in clean.split() if t.strip(".,!?;:\"'()[]{}।|")]
    if not tokens:
        return []

    dur = max(0.35, end_sec - start_sec)
    weights = [max(2.0, len(re.sub(r"[\u093e-\u094f\u0900-\u0903\u0962\u0963]", "", t)) * 0.9 + 1.0) for t in tokens]
    total_w = sum(weights)

    word_spans = []
    cur_t = start_sec
    for tok, w in zip(tokens, weights):
        w_dur = dur * (w / total_w)
        word_spans.append({
            "text": tok,
            "startFrame": int(round(cur_t * fps)),
            "endFrame": max(int(round(cur_t * fps)) + 2, int(round((cur_t + w_dur) * fps))),
        })
        cur_t += w_dur

    segments: List[Dict[str, Any]] = []
    i = 0
    n = len(word_spans)
    while i < n:
        rem = n - i
        take = 4 if rem == 4 else (2 if rem == 2 else min(3, rem))
        if rem - take == 1:
            take = max(2, take - 1)
        grp = word_spans[i : i + take]
        segments.append({
            "startFrame": grp[0]["startFrame"],
            "endFrame": grp[-1]["endFrame"],
            "words": grp,
        })
        i += take

    for k in range(len(segments) - 1):
        segments[k]["endFrame"] = segments[k + 1]["startFrame"]
    if segments:
        segments[-1]["endFrame"] = max(segments[-1]["endFrame"], int(round(end_sec * fps)))
    return segments


_STUDIO_ROOT = Path(__file__).resolve().parents[1]
_AUDIO_ASSET_CACHE: Dict[str, Optional[np.ndarray]] = {}


def ensure_phase3_sfx_assets(sfx_dir: Optional[Path] = None) -> Dict[str, Path]:
    """Synthesize clean, subtle local WAV SFX into assets/sfx/ if any are missing (100% zero-cost)."""
    target_dir = sfx_dir or (_STUDIO_ROOT / "assets" / "sfx")
    target_dir.mkdir(parents=True, exist_ok=True)
    sr = float(SAMPLE_RATE)
    rng = np.random.default_rng(31415)

    def _finish_norm(sig: np.ndarray, peak: float = 0.85) -> np.ndarray:
        fade = min(sig.size // 6, int(sr * 0.008))
        if fade > 2:
            sig = sig.copy()
            sig[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
            sig[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        pk = float(np.max(np.abs(sig)) + 1e-6)
        return np.clip((sig / pk) * peak, -0.95, 0.95).astype(np.float32)

    builders: Dict[str, Any] = {}

    def _build_whoosh() -> np.ndarray:
        dur = 0.28
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        noise = rng.normal(0.0, 1.0, t.size).astype(np.float32)
        soft_lo = np.convolve(noise, np.ones(42, dtype=np.float32) / 42.0, mode="same")
        soft_mid = np.convolve(noise, np.ones(14, dtype=np.float32) / 14.0, mode="same")
        sweep = np.sin(np.pi * t / dur)
        sig = (soft_lo * (1.0 - 0.55 * sweep) + soft_mid * (0.65 * sweep)) * (sweep ** 1.8)
        return _finish_norm(sig, 0.82)

    def _build_paper_flip() -> np.ndarray:
        dur = 0.22
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        noise = rng.normal(0.0, 1.0, t.size).astype(np.float32)
        # Differentiated filtered noise gives crisp paper friction without harsh hiss
        crisp = np.diff(noise, prepend=0.0)
        crisp = np.convolve(crisp, np.ones(7, dtype=np.float32) / 7.0, mode="same")
        body = np.convolve(noise, np.ones(16, dtype=np.float32) / 16.0, mode="same")
        env1 = np.exp(-((t - 0.045) / 0.022) ** 2) * 0.55
        env2 = np.exp(-((t - 0.115) / 0.040) ** 2) * 1.00
        env = env1 + env2
        sig = (0.72 * crisp + 0.28 * body) * env
        return _finish_norm(sig, 0.84)

    def _build_sub_boom() -> np.ndarray:
        dur = 0.50
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 118.0 * np.exp(-t * 8.5) + 36.0
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        core = np.sin(phase) + 0.22 * np.sin(2.0 * phase)
        env = (1.0 - np.exp(-t * 140.0)) * np.exp(-t * 5.8)
        return _finish_norm((core * env).astype(np.float32), 0.86)

    def _build_tick() -> np.ndarray:
        dur = 0.065
        t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        burst = rng.normal(0.0, 1.0, t.size).astype(np.float32)
        click = np.convolve(np.diff(burst, prepend=0.0), np.ones(4, dtype=np.float32) / 4.0, mode="same") * np.exp(-t * 150.0)
        tone = (0.75 * np.sin(2.0 * np.pi * 2250.0 * t) + 0.25 * np.sin(2.0 * np.pi * 4300.0 * t)) * np.exp(-t * 88.0)
        return _finish_norm((0.45 * click + 0.55 * tone).astype(np.float32), 0.78)

    builders = {
        "whoosh.wav": _build_whoosh,
        "paper_flip.wav": _build_paper_flip,
        "sub_boom.wav": _build_sub_boom,
        "tick.wav": _build_tick,
    }
    out_paths: Dict[str, Path] = {}
    for fname, fn in builders.items():
        fp = target_dir / fname
        if not fp.is_file() or fp.stat().st_size < 1000:
            _write_wav(fp, fn())
        out_paths[fname] = fp
    return out_paths


def _load_audio_asset_pcm44k(rel_path: str) -> Optional[np.ndarray]:
    """Decode a real studio BGM (.mp3) or HD SFX (.wav) asset to mono float32 44.1kHz with in-memory cache."""
    if rel_path in _AUDIO_ASSET_CACHE:
        return _AUDIO_ASSET_CACHE[rel_path]
    fp = _STUDIO_ROOT / rel_path
    if not fp.is_file():
        _AUDIO_ASSET_CACHE[rel_path] = None
        return None
    try:
        ff = find_ffmpeg()
        res = subprocess.run(
            [ff, "-y", "-i", str(fp), "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
            capture_output=True,
            timeout=20,
        )
        if res.returncode == 0 and res.stdout:
            arr = np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0
            _AUDIO_ASSET_CACHE[rel_path] = arr
            return arr
    except Exception:
        pass
    _AUDIO_ASSET_CACHE[rel_path] = None
    return None


def _generate_sfx_and_bed(
    total_samples: int,
    beats_timing: List[Dict[str, Any]],
    voice_samples: Optional[np.ndarray] = None,
    edit_profile: Optional[Dict[str, Any]] = None,
) -> np.ndarray:
    """V10.0 Topic-Matched Real Studio BGM + Smooth Auto Voice-Ducking + Real Beat-Synced HD SFX."""
    bgm = np.zeros(total_samples, dtype=np.float32)
    sfx = np.zeros(total_samples, dtype=np.float32)
    rng = np.random.default_rng(77)
    sr = float(SAMPLE_RATE)
    t_all = np.arange(total_samples, dtype=np.float32) / sr
    dur_total = total_samples / sr

    def _add(buf: np.ndarray, start_s: float, sig: np.ndarray, gain: float):
        idx = int(round(start_s * SAMPLE_RATE))
        if idx >= total_samples or idx < 0 or sig is None or sig.size == 0:
            return
        end = min(total_samples, idx + sig.size)
        buf[idx:end] += sig[: end - idx] * gain

    ep = edit_profile or {}
    bgm_name = str(ep.get("bgm_track") or "epic_editorial").strip()
    sfx_mult = float(ep.get("sfx_intensity") or 0.90)

    # 1. Try loading REAL Studio BGM track matching topic mood (seamless loop + RMS balance)
    real_bgm = _load_audio_asset_pcm44k(f"assets/bgm/generated_v2/{bgm_name}.mp3")
    if real_bgm is None and bgm_name != "epic_editorial":
        real_bgm = _load_audio_asset_pcm44k("assets/bgm/generated_v2/epic_editorial.mp3")

    if real_bgm is not None and real_bgm.size > int(SAMPLE_RATE * 2.0):
        reps = int(math.ceil(total_samples / float(real_bgm.size)))
        looped = np.tile(real_bgm, reps)[:total_samples].astype(np.float32)
        rms = float(np.sqrt(np.mean(looped ** 2)) + 1e-6)
        target_rms = 0.095 if bgm_name == "epic_editorial" else 0.105
        bgm = np.clip(looped * min(1.8, target_rms / rms), -0.45, 0.45)
        print(f"[V10-Audio] Loaded REAL topic-matched BGM -> assets/bgm/generated_v2/{bgm_name}.mp3 (sfx_mult={sfx_mult:.2f})")
    else:
        # Procedural fallback bed if asset missing
        bpm = 110.0
        beat_s = 60.0 / bpm
        step_s = beat_s / 2.0
        chords = [
            (65.41, 130.81, 155.56, 196.00),
            (51.91, 103.83, 130.81, 155.56),
            (77.78, 155.56, 196.00, 233.08),
            (49.00, 98.00, 123.47, 146.83),
        ]
        bar_s = beat_s * 4.0
        n_bars = int(math.ceil(dur_total / bar_s))
        for bi in range(n_bars):
            b_start = bi * bar_s
            b_len = min(bar_s + 0.08, dur_total - b_start)
            if b_len <= 0.05:
                break
            n_s = int(b_len * SAMPLE_RATE)
            tb = np.arange(n_s, dtype=np.float32) / sr
            f0, f1, f2, f3 = chords[bi % len(chords)]
            pad = (
                0.46 * np.sin(2 * np.pi * f0 * tb)
                + 0.24 * np.sin(2 * np.pi * f1 * tb)
                + 0.16 * np.sin(2 * np.pi * f2 * tb)
                + 0.14 * np.sin(2 * np.pi * f3 * tb)
            )
            env = np.minimum(1.0, tb / 0.14) * np.minimum(1.0, np.maximum(0.0, (b_len - tb) / 0.14))
            _add(bgm, b_start, (pad * env).astype(np.float32), 0.11)

        t_kick = np.linspace(0, 0.22, int(SAMPLE_RATE * 0.22), endpoint=False, dtype=np.float32)
        k_freq = 108.0 * np.exp(-t_kick * 16.0) + 42.0
        kick_sig = np.sin(2 * np.pi * np.cumsum(k_freq) / sr) * np.exp(-t_kick * 11.5)
        n_steps = int(dur_total / step_s)
        for st in range(n_steps):
            if (st % 8) in (0, 4):
                _add(bgm, st * step_s, kick_sig, 0.15)

    # Smooth fade-in/out + gentle pre-leveling (single smooth sidechain handles ducking — zero double-duck pumping!)
    fade_in = np.minimum(1.0, t_all / 0.55)
    fade_out = np.minimum(1.0, np.maximum(0.0, (t_all[-1] - t_all) / 1.25))
    bgm *= (fade_in * fade_out).astype(np.float32)

    if voice_samples is not None and voice_samples.size == total_samples:
        win = int(SAMPLE_RATE * 0.05)
        n_w = total_samples // win
        if n_w > 6:
            v_rms = np.sqrt(np.mean(voice_samples[: n_w * win].reshape(n_w, win) ** 2, axis=1))
            # Very slow 350ms envelope so BGM breathes calmly instead of pumping per syllable
            sm = np.convolve(v_rms, np.ones(7, dtype=np.float32) / 7.0, mode="same")
            speaking = np.clip(sm / 0.055, 0.0, 1.0)
            duck_w = 0.88 - 0.18 * speaking
            duck_full = np.repeat(duck_w, win)
            if duck_full.size < total_samples:
                duck_full = np.pad(duck_full, (0, total_samples - duck_full.size), constant_values=0.80)
            bgm *= duck_full[:total_samples].astype(np.float32)

    # 2. Load REAL HD SFX assets with clean normalization & procedural fallbacks
    def _norm_sfx(arr: Optional[np.ndarray], fallback: np.ndarray) -> np.ndarray:
        if arr is not None and arr.size > 400:
            pk = float(np.max(np.abs(arr)) + 1e-6)
            return (arr / pk).astype(np.float32)
        return fallback

    t_thump = np.linspace(0, 0.42, int(SAMPLE_RATE * 0.42), endpoint=False, dtype=np.float32)
    f_sw = 135.0 * np.exp(-t_thump * 9.0) + 38.0
    proc_thump = np.sin(2 * np.pi * np.cumsum(f_sw) / sr) * np.exp(-t_thump * 6.8)

    t_wh = np.linspace(0, 0.24, int(SAMPLE_RATE * 0.24), endpoint=False, dtype=np.float32)
    wh_noise = rng.normal(0, 1, t_wh.size).astype(np.float32)
    proc_whoosh = np.convolve(wh_noise, np.ones(16, dtype=np.float32) / 16.0, mode="same") * (np.sin(np.pi * t_wh / 0.24) ** 2)

    t_pop = np.linspace(0, 0.12, int(SAMPLE_RATE * 0.12), endpoint=False, dtype=np.float32)
    proc_pop = np.sin(2 * np.pi * (540.0 + 420.0 * np.exp(-t_pop * 26.0)) * t_pop) * np.exp(-t_pop * 24.0)

    t_ris = np.linspace(0, 0.70, int(SAMPLE_RATE * 0.70), endpoint=False, dtype=np.float32)
    ris_noise = rng.normal(0, 1, t_ris.size).astype(np.float32)
    ris_tone = np.sin(2 * np.pi * np.cumsum(180.0 + 520.0 * (t_ris / 0.70) ** 2) / sr)
    proc_riser = (0.35 * np.convolve(ris_noise, np.ones(12, dtype=np.float32) / 12.0, mode="same") + 0.65 * ris_tone) * ((t_ris / 0.70) ** 2.2)

    t_mk = np.linspace(0, 0.30, int(SAMPLE_RATE * 0.30), endpoint=False, dtype=np.float32)
    mk_noise = rng.normal(0, 1, t_mk.size).astype(np.float32)
    marker_sig = np.convolve(np.diff(mk_noise, prepend=0.0), np.ones(8, dtype=np.float32) / 8.0, mode="same") * (np.sin(np.pi * t_mk / 0.30) ** 1.5)

    t_rad = np.linspace(0, 0.42, int(SAMPLE_RATE * 0.42), endpoint=False, dtype=np.float32)
    radar_sig = (0.7 * np.sin(2 * np.pi * 1046.5 * t_rad) + 0.3 * np.sin(2 * np.pi * 1567.98 * t_rad)) * np.exp(-t_rad * 7.5)

    ensure_phase3_sfx_assets()
    hd_whoosh = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/whoosh.wav"), proc_whoosh)
    hd_paper = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/paper_flip.wav"), marker_sig)
    hd_boom = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/sub_boom.wav"), proc_thump)
    hd_tick = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/tick.wav"), proc_pop)
    hd_riser = _norm_sfx(_load_audio_asset_pcm44k("assets/sfx/cinematic_riser.wav"), proc_riser)

    # Selective, filmic micro-SFX (-20 dB to -17 dB) — NO harsh pops on every single cut!
    vol_scale = min(1.0, max(0.45, sfx_mult))
    theme_key_low = str(ep.get("theme_key") or "").strip().lower()
    arch_low = str(ep.get("architecture") or "").strip().lower()
    combo_low = str(ep.get("combo_id") or "").strip().lower()
    is_newspaper_theme = (
        theme_key_low in ("newspaper_cream", "newspaper_noir")
        or arch_low in ("vox_editorial", "noir_dossier")
        or bool(ep.get("is_light_surface"))
        or "newspaper" in combo_low
    )
    trans_sfx = hd_paper if is_newspaper_theme else hd_whoosh
    trans_lead = 0.06

    # Gentle opening cue
    _add(sfx, 0.0, hd_boom, 0.13 * vol_scale)

    # Selective cues ONLY on meaningful moments (map flyover, press clipping, hero stat, finale)
    for idx, bt in enumerate(beats_timing):
        if idx == 0:
            continue
        t0 = float(bt.get("start_sec") or 0.0)
        arch = str(bt.get("archetype") or "")
        role = str(bt.get("role") or "")
        if role in ("geo", "map") or arch == "map_zoom":
            _add(sfx, max(0.0, t0 - 0.08), hd_whoosh, 0.105 * vol_scale)
        elif role in ("proof", "newspaper") or arch in ("proof_card", "web_evidence", "headline_cutout"):
            _add(sfx, max(0.0, t0 - trans_lead), hd_paper, 0.115 * vol_scale)
        elif role in ("data", "scale") or arch == "stat_card":
            _add(sfx, t0, hd_boom, 0.095 * vol_scale)
        elif idx == len(beats_timing) - 1:
            _add(sfx, t0, hd_boom, 0.11 * vol_scale)
        elif idx % 3 == 0:
            # Sparse soft texture accent so edits stay fluid, never staccato
            _add(sfx, max(0.0, t0 - trans_lead), trans_sfx, 0.085 * vol_scale)

    return np.clip(bgm + sfx, -0.95, 0.95).astype(np.float32)



def _synthesize_chunk_gemini_tts(
    client: httpx.Client,
    tts_text: str,
    speaker: str,
    voice_name_override: str = "",
    style_prompt: str = "",
) -> Tuple[bytes, str, str]:
    """Synthesize spoken Hindi/Hinglish via Gemini TTS.

    Legacy callers omit `style_prompt` (preserves exact prior payload); v16 continuous-paragraph
    callers may pass an acting/style prompt to match persona delivery.
    """
    voice_name = resolve_gemini_voice_name(speaker, voice_name_override)
    keys = get_gemini_keys("tts")
    if not keys:
        raise RuntimeError("No GEMINI_API_KEY / GEMINI_API_KEYS configured for TTS")
    # Accent-lock guard: ensure first spoken token is Devanagari (no foreign English lead)
    safe_tts_text = _ensure_devanagari_lead(tts_text)[:3200]
    prompt_text = f"{style_prompt.strip()}\n\n{safe_tts_text}" if style_prompt and style_prompt.strip() else safe_tts_text

    errors: List[str] = []
    for k_idx, g_key in enumerate(keys, 1):
        key_all_429 = True
        for model in _GEMINI_TTS_MODELS:
            if (g_key, model) in _EXHAUSTED_TTS_PAIRS:
                continue
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={g_key}"
            payload = {
                "contents": [{"parts": [{"text": prompt_text}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": voice_name}
                        }
                    },
                },
            }
            for attempt in range(2):
                try:
                    r = client.post(url, json=payload)
                    if r.status_code == 200:
                        parts = (((r.json().get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                        inl = next((p.get("inlineData") for p in parts if p.get("inlineData")), None)
                        if inl and inl.get("data"):
                            raw = base64.b64decode(inl["data"])
                            if len(raw) > 2000:
                                tag = f"{model}" if len(keys) == 1 else f"{model}#k{k_idx}"
                                return raw, str(inl.get("mimeType") or "audio/wav"), tag
                        errors.append(f"k{k_idx}/{model}:empty")
                        key_all_429 = False
                        break
                    elif r.status_code == 429:
                        _EXHAUSTED_TTS_PAIRS.add((g_key, model))
                        errors.append(f"k{k_idx}/{model}:HTTP_429")
                        break  # Immediately move to next model/key — zero wasted duplicate 429 hit!
                    elif r.status_code in (500, 502, 503, 504):
                        key_all_429 = False
                        errors.append(f"k{k_idx}/{model}:HTTP_{r.status_code}")
                        _tts_time.sleep(2.0 * (attempt + 1))
                    else:
                        key_all_429 = False
                        errors.append(f"k{k_idx}/{model}:HTTP_{r.status_code}")
                        break
                except Exception as exc:
                    key_all_429 = False
                    errors.append(f"k{k_idx}/{model}:{str(exc)[:36]}")
                    _tts_time.sleep(1.2)
        if key_all_429 and len(keys) > 1:
            mark_key_exhausted(g_key, "tts")

    # Clear pair cache on complete failure so outer queue breather retry gets a fresh pass
    _EXHAUSTED_TTS_PAIRS.clear()
    raise RuntimeError("Gemini TTS failed: " + " | ".join(errors[:8]))


def _beat_id_of(beat: Dict[str, Any], idx: int) -> Any:
    """Resolve beat identifier defensively without crashing on missing beat_id."""
    bid = beat.get("beat_id")
    if bid is None or bid == "":
        bid = beat.get("id")
    if bid is None or bid == "":
        bid = beat.get("shot_id")
    return bid if (bid is not None and bid != "") else (idx + 1)


def _caption_text_of(beat: Dict[str, Any]) -> str:
    """Resolve readable caption text defensively across heterogeneous beat schemas."""
    return str(
        beat.get("caption_text")
        or beat.get("spoken_caption")
        or beat.get("caption")
        or beat.get("tts_devanagari")
        or beat.get("tts_text")
        or beat.get("headline")
        or ""
    ).strip()


def _synthesize_all_gemini_single_shot(
    client: httpx.Client,
    beats: List[Dict[str, Any]],
    work_dir: Path,
    fps: int,
    speaker: str,
    pace: float,
    voice_name: str = "",
) -> Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]], str]:
    """
    10X QUOTA SAVER: Synthesizes the ENTIRE Short in 1 SINGLE Gemini TTS call
    (falls back to 2 chunks ONLY if duration check flags truncation).
    Applies normalize_tts_hindi() strictly to spoken TTS input — caption_text stays untouched.
    """
    beat_texts: List[str] = []
    total_words = 0
    for b in beats:
        raw_t = str(b.get("tts_devanagari") or b.get("caption_text") or "").strip()
        t = normalize_tts_hindi(raw_t)
        if t and not t.endswith(("।", "?", "!", ".")):
            t += "।"
        beat_texts.append(t)
        total_words += len(str(b.get("caption_text") or raw_t).split())

    resolved_voice = resolve_gemini_voice_name(speaker, voice_name)
    # Keep exact 1.0x pitch/time fidelity whenever pace <= 1.015 (zero metallic atempo artifacts!)
    gem_tempo = 1.0 if float(pace or 1.0) <= 1.015 else min(1.06, float(pace))
    full_text = _ensure_devanagari_lead("\n\n".join(beat_texts))
    min_expected_dur = max(12.0, total_words * 0.19)

    # Attempt 1: 1 SINGLE API call for the entire video!
    raw_g, mime_g, g_mod = _synthesize_chunk_gemini_tts(client, full_text, speaker, voice_name_override=resolved_voice)
    pcm_all = _audio_bytes_to_pcm44k(raw_g, mime_g, work_dir, 99, atempo=gem_tempo)
    pcm_all = _trim_silence(pcm_all, pad_ms=145)
    full_dur = pcm_all.size / float(SAMPLE_RATE)

    if full_dur >= min_expected_dur:
        spans = _align_single_shot_beats(pcm_all, beats, offset_sec=0.0)
        tail = np.zeros(int(SAMPLE_RATE * 0.18), dtype=np.float32)
        voice_raw = np.concatenate([pcm_all, tail])
        beat_timings: List[Dict[str, Any]] = []
        all_captions: List[Dict[str, Any]] = []
        for idx, (b, (s_sec, e_sec)) in enumerate(zip(beats, spans)):
            sf = int(round(s_sec * fps))
            ef = max(sf + 12, int(round(e_sec * fps)))
            beat_timings.append({
                "beat_id": _beat_id_of(b, idx),
                "role": b.get("role", ""),
                "archetype": b.get("archetype", "real_photo"),
                "start_sec": round(s_sec, 3),
                "end_sec": round(e_sec, 3),
                "start_frame": sf,
                "end_frame": ef,
                "duration_frames": max(12, ef - sf),
            })
            all_captions.extend(_build_beat_captions(_caption_text_of(b), s_sec, e_sec, fps=fps))
        print(f"[V2-Voice] 1-SHOT Gemini TTS SUCCESS ({g_mod}/{resolved_voice}, tempo={gem_tempo:.2f}x): {len(beats)} beats in 1 API call ({full_dur:.2f}s)!")
        return voice_raw, beat_timings, all_captions, f"Gemini 1-Shot TTS ({g_mod}/{resolved_voice}, {gem_tempo:.2f}x)"

    # Safety Fallback: 2-Chunk synthesis (only 2 API calls total if single-shot truncated!)
    print(f"[V2-Voice WARN] 1-Shot audio too short ({full_dur:.1f}s < {min_expected_dur:.1f}s) -> running 2-chunk fallback...")
    mid = max(1, len(beats) // 2)
    chunks = [(beats[:mid], beat_texts[:mid]), (beats[mid:], beat_texts[mid:])]
    parts: List[np.ndarray] = []
    beat_timings = []
    all_captions = []
    cursor_sec = 0.0
    gap_samples = int(SAMPLE_RATE * 0.16)
    last_mod = g_mod

    for c_idx, (c_beats, c_texts) in enumerate(chunks):
        b_offset = 0 if c_idx == 0 else mid
        r_c, m_c, last_mod = _synthesize_chunk_gemini_tts(client, "\n\n".join(c_texts), speaker, voice_name_override=resolved_voice)
        c_pcm = _trim_silence(_audio_bytes_to_pcm44k(r_c, m_c, work_dir, 90 + c_idx, atempo=gem_tempo), pad_ms=145)
        c_spans = _align_single_shot_beats(c_pcm, c_beats, offset_sec=cursor_sec)
        for j, (b, (s_sec, e_sec)) in enumerate(zip(c_beats, c_spans)):
            sf = int(round(s_sec * fps))
            ef = max(sf + 12, int(round(e_sec * fps)))
            beat_timings.append({
                "beat_id": _beat_id_of(b, b_offset + j),
                "role": b.get("role", ""),
                "archetype": b.get("archetype", "real_photo"),
                "start_sec": round(s_sec, 3),
                "end_sec": round(e_sec, 3),
                "start_frame": sf,
                "end_frame": ef,
                "duration_frames": max(12, ef - sf),
            })
            all_captions.extend(_build_beat_captions(_caption_text_of(b), s_sec, e_sec, fps=fps))
        parts.append(c_pcm)
        cursor_sec += c_pcm.size / float(SAMPLE_RATE)
        if c_idx == 0:
            parts.append(np.zeros(gap_samples, dtype=np.float32))
            cursor_sec += gap_samples / float(SAMPLE_RATE)
        else:
            parts.append(np.zeros(int(SAMPLE_RATE * 0.18), dtype=np.float32))

    return np.concatenate(parts), beat_timings, all_captions, f"Gemini 2-Chunk TTS ({last_mod}/{resolved_voice}, {gem_tempo:.2f}x)"


_SPEAKER_TO_EDGE_VOICE = {
    "shubh": "hi-IN-MadhurNeural",
    "aditya": "hi-IN-MadhurNeural",
    "rahul": "hi-IN-MadhurNeural",
    "ritu": "en-US-AvaMultilingualNeural",
    "priya": "en-US-AvaMultilingualNeural",
}


def _synthesize_all_elevenlabs(
    client: httpx.Client,
    beats: List[Dict[str, Any]],
    work_dir: Path,
    fps: int,
    speaker: str,
) -> Optional[Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]], str]]:
    """Tier 2 Non-SynthID Studio Voice via ElevenLabs Multilingual v2 (active automatically if ELEVENLABS_API_KEY is set)."""
    el_key = (os.getenv("ELEVENLABS_API_KEY") or "").strip()
    if not el_key:
        return None
    voice_id = (os.getenv("ELEVENLABS_VOICE_ID") or "pNInz6obpgDQGcFmaJgB").strip()
    parts: List[np.ndarray] = []
    beat_timings: List[Dict[str, Any]] = []
    all_captions: List[Dict[str, Any]] = []
    cursor_sec = 0.0
    try:
        for idx, b in enumerate(beats):
            tts_txt = str(b.get("tts_devanagari") or b.get("caption_text") or "").strip()
            if not tts_txt:
                continue
            r = client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
                headers={"xi-api-key": el_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                json={
                    "text": tts_txt[:500],
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.42, "similarity_boost": 0.78, "style": 0.35, "use_speaker_boost": True},
                },
                timeout=30.0,
            )
            if r.status_code != 200 or len(r.content) < 2000:
                return None
            pcm = _trim_silence(_audio_bytes_to_pcm44k(r.content, "audio/mpeg", work_dir, 400 + idx, atempo=1.06), pad_ms=48)
            bdur = pcm.size / float(SAMPLE_RATE)
            s_sec, e_sec = cursor_sec, cursor_sec + bdur
            sf, ef = int(round(s_sec * fps)), max(int(round(s_sec * fps)) + 12, int(round(e_sec * fps)))
            parts.append(pcm)
            pause_s = 0.09 if idx == 0 else (0.14 if idx % 3 == 0 else 0.10)
            if idx < len(beats) - 1:
                parts.append(np.zeros(int(SAMPLE_RATE * pause_s), dtype=np.float32))
                cursor_sec = e_sec + pause_s
            else:
                parts.append(np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32))
                cursor_sec = e_sec + 0.10
            beat_timings.append({
                "beat_id": _beat_id_of(b, idx), "archetype": b.get("archetype", "real_photo"),
                "start_sec": round(s_sec, 3), "end_sec": round(e_sec, 3),
                "start_frame": sf, "end_frame": ef, "duration_frames": max(12, ef - sf),
            })
            all_captions.extend(_build_beat_captions(_caption_text_of(b), s_sec, e_sec, fps=fps))
        if parts:
            print(f"[V12-Voice] Non-SynthID ElevenLabs Studio Voice SUCCESS ({len(beats)} beats)!")
            return np.concatenate(parts), beat_timings, all_captions, "ElevenLabs Studio Neural (Non-SynthID)"
    except Exception as exc:
        print(f"[V12-Voice WARN] ElevenLabs skipped: {exc}")
    return None


def _synthesize_all_edge_neural(
    beats: List[Dict[str, Any]],
    work_dir: Path,
    fps: int,
    speaker: str,
    pace: float = 1.12,
) -> Optional[Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]], str]]:
    """
    V13.0 Non-SynthID Male Documentary Voice (hi-IN-MadhurNeural -> hi-IN-MadhurNeural).
    Speaks Roman-Hinglish & English brand/tech names (OpenAI, DevDay, CXMT, Nvidia) natively with
    zero Google SynthID watermark, 3x per-beat retry, and crisp documentary pacing!
    """
    try:
        import asyncio
        import edge_tts
    except Exception as exc:
        print(f"[V13-Voice WARN] edge-tts unavailable: {exc}")
        return None

    spk_low = str(speaker or "shubh").lower()
    is_female = spk_low in ("ritu", "priya")
    env_v = (os.getenv("EDGE_TTS_VOICE") or "").strip()
    if "andrew" in env_v.lower() or env_v.lower().startswith("en-us-"):
        env_v = ""
    # Ignore legacy non-Indian/Italian voices like Giuseppe or female Swara when male speaker requested
    if env_v and "Neural" in env_v and "Giuseppe" not in env_v and (is_female or "Swara" not in env_v):
        pref_v = env_v
    else:
        pref_v = _SPEAKER_TO_EDGE_VOICE.get(spk_low, "hi-IN-MadhurNeural")

    if is_female:
        voice_candidates = list(dict.fromkeys([pref_v, "en-US-AvaMultilingualNeural", "en-IN-NeerjaNeural"]))
    else:
        # STRICT MALE LOCK: NEVER fall back to female SwaraNeural!
        voice_candidates = list(dict.fromkeys([pref_v, "hi-IN-MadhurNeural", "hi-IN-MadhurNeural", "en-US-BrianMultilingualNeural"]))

    base_pace = max(1.04, min(1.22, float(pace or 1.14)))

    async def _try_voice(v_id: str) -> Optional[List[Tuple[int, Dict[str, Any], Path, float]]]:
        generated: List[Tuple[int, Dict[str, Any], Path, float]] = []
        for idx, b in enumerate(beats):
            raw_txt = str(b.get("caption_text") or b.get("tts_devanagari") or "").strip()
            if not raw_txt:
                continue
            clean_txt = normalize_tts_hindi(raw_txt)
            clean_txt = re.sub(r"[।|]+", ".", clean_txt)
            clean_txt = re.sub(r"([.,!?])([A-Za-z])", r"\1 \2", clean_txt)
            clean_txt = re.sub(r"\s+", " ", clean_txt).strip()
            if not clean_txt.endswith((".", "?", "!")):
                clean_txt += "."

            arch = str(b.get("archetype") or "")
            beat_tempo = min(1.08, max(1.0, base_pace))

            out_mp3 = work_dir / f"edge_{v_id}_{idx + 1:02d}.mp3"
            ok = False
            last_err = ""
            for attempt in range(3):
                try:
                    comm = edge_tts.Communicate(clean_txt[:480], voice=v_id)
                    await comm.save(str(out_mp3))
                    if out_mp3.is_file() and out_mp3.stat().st_size > 1000:
                        ok = True
                        break
                    last_err = "empty_mp3"
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
                    await asyncio.sleep(0.4 * (attempt + 1))
            if not ok:
                print(f"[V13-Voice WARN] edge-tts voice={v_id} beat {idx + 1} failed after 3 tries: {last_err}")
                for _, _, fp_old, _ in generated:
                    fp_old.unlink(missing_ok=True)
                return None
            generated.append((idx, b, out_mp3, beat_tempo))
        return generated if generated else None

    try:
        chosen_voice = ""
        chosen_files: Optional[List[Tuple[int, Dict[str, Any], Path, float]]] = None
        for v_cand in voice_candidates:
            res_files = asyncio.run(_try_voice(v_cand))
            if res_files:
                chosen_voice = v_cand
                chosen_files = res_files
                break
        if not chosen_files:
            return None

        parts: List[np.ndarray] = []
        beat_timings: List[Dict[str, Any]] = []
        all_captions: List[Dict[str, Any]] = []
        cursor_sec = 0.0

        for idx, b, tmp_mp3, beat_tempo in chosen_files:
            raw_mp3 = tmp_mp3.read_bytes()
            tmp_mp3.unlink(missing_ok=True)
            pcm = _trim_silence(_audio_bytes_to_pcm44k(raw_mp3, "audio/mpeg", work_dir, 300 + idx, atempo=beat_tempo), pad_ms=36)
            bdur = pcm.size / float(SAMPLE_RATE)
            s_sec, e_sec = cursor_sec, cursor_sec + bdur
            sf = int(round(s_sec * fps))
            ef = max(sf + 10, int(round(e_sec * fps)))
            arch = str(b.get("archetype") or "")
            # Crisp documentary cut rhythm (70ms-105ms breath pauses)
            pause_s = 0.075 if idx == 0 else (0.105 if arch in ("stat_card", "headline_cutout", "timeline_reveal") else 0.080)
            parts.append(pcm)
            if idx < len(chosen_files) - 1:
                parts.append(np.zeros(int(SAMPLE_RATE * pause_s), dtype=np.float32))
                cursor_sec = e_sec + pause_s
            else:
                parts.append(np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32))
                cursor_sec = e_sec + 0.10
            beat_timings.append({
                "beat_id": _beat_id_of(b, idx),
                "archetype": arch,
                "start_sec": round(s_sec, 3),
                "end_sec": round(e_sec, 3),
                "start_frame": sf,
                "end_frame": ef,
                "duration_frames": max(10, ef - sf),
            })
            all_captions.extend(_build_beat_captions(_caption_text_of(b), s_sec, e_sec, fps=fps))

        if parts:
            print(f"[V13-Voice] Male Non-SynthID ({chosen_voice}) SUCCESS: {len(chosen_files)} beats!")
            return np.concatenate(parts), beat_timings, all_captions, f"Edge Neural ({chosen_voice}, Non-SynthID)"
    except Exception as exc:
        print(f"[V13-Voice WARN] Edge Neural error: {type(exc).__name__}: {exc}")
    return None



def _synthesize_all_google_cloud_tts(
    client: httpx.Client,
    beats: List[Dict[str, Any]],
    work_dir: Path,
    fps: int,
    speaker: str,
    pace: float = 1.04,
) -> Optional[Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]], str]]:
    """
    Official Google Cloud Text-to-Speech (hi-IN-Neural2-B / hi-IN-Chirp3-HD):
    - 1M characters/month free tier, crisp official Google Indian male voice, zero Gemini preview SynthID.
    - Activates automatically when GOOGLE_CLOUD_TTS_KEY is configured in env/secrets.
    """
    api_key = (os.getenv("GOOGLE_CLOUD_TTS_KEY") or "").strip()
    if not api_key:
        return None
    voice_name = (os.getenv("GOOGLE_CLOUD_TTS_VOICE") or "hi-IN-Neural2-B").strip()
    sp_rate = max(0.88, min(1.22, float(pace or 1.04)))
    parts: List[np.ndarray] = []
    beat_timings: List[Dict[str, Any]] = []
    all_captions: List[Dict[str, Any]] = []
    cursor_sec = 0.0
    ff = find_ffmpeg()

    for idx, b in enumerate(beats):
        tts_txt = str(b.get("tts_text") or b.get("caption_text") or "").strip()
        cap_txt = str(b.get("caption_text") or tts_txt).strip()
        if not tts_txt:
            continue
        try:
            r = client.post(
                f"https://texttospeech.googleapis.com/v1/text:synthesize?key={api_key}",
                json={
                    "input": {"text": tts_txt},
                    "voice": {"languageCode": "hi-IN", "name": voice_name},
                    "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SAMPLE_RATE, "speakingRate": sp_rate},
                },
                timeout=20.0,
            )
            if r.status_code != 200:
                print(f"[GoogleCloud-TTS WARN] HTTP {r.status_code}: {r.text[:120]}")
                return None
            wav_bytes = base64.b64decode(r.json().get("audioContent") or "")
            raw_p = work_dir / f"gcloud_b{idx}.wav"
            raw_p.write_bytes(wav_bytes)
            pcm = subprocess.run(
                [ff, "-y", "-i", str(raw_p), "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
                capture_output=True, timeout=15,
            )
            raw_p.unlink(missing_ok=True)
            if pcm.returncode != 0 or not pcm.stdout:
                return None
            arr = _trim_silence(np.frombuffer(pcm.stdout, dtype=np.int16).astype(np.float32) / 32768.0)
        except Exception as exc:
            print(f"[GoogleCloud-TTS WARN] {exc}")
            return None

        dur = arr.size / float(SAMPLE_RATE)
        s_sec, e_sec = cursor_sec, cursor_sec + dur
        beat_timings.append({
            "beat_id": b.get("beat_id", idx + 1),
            "start_sec": round(s_sec, 3),
            "end_sec": round(e_sec, 3),
            "start_frame": int(round(s_sec * fps)),
            "end_frame": max(int(round(s_sec * fps)) + 10, int(round(e_sec * fps))),
            "duration_frames": max(10, int(round(dur * fps))),
        })
        words = [w for w in cap_txt.split() if w]
        if words:
            step = dur / float(len(words))
            for wi in range(0, len(words), 3):
                chunk = words[wi : wi + 3]
                cs = s_sec + wi * step
                ce = s_sec + min(len(words), wi + len(chunk)) * step
                all_captions.append({
                    "text": " ".join(chunk),
                    "startFrame": int(round(cs * fps)),
                    "endFrame": max(int(round(cs * fps)) + 3, int(round(ce * fps))),
                    "words": [
                        {
                            "word": w,
                            "startFrame": int(round((s_sec + (wi + k) * step) * fps)),
                            "endFrame": max(int(round((s_sec + (wi + k) * step) * fps)) + 2, int(round((s_sec + (wi + k + 1) * step) * fps))),
                        }
                        for k, w in enumerate(chunk)
                    ],
                })
        parts.append(arr)
        gap = 0.08 if idx < len(beats) - 1 else 0.10
        parts.append(np.zeros(int(SAMPLE_RATE * gap), dtype=np.float32))
        cursor_sec = e_sec + gap

    if not parts:
        return None
    print(f"[GoogleCloud-TTS] Synthesized {len(beat_timings)} beats via {voice_name} ({cursor_sec:.2f}s)!")
    return np.concatenate(parts), beat_timings, all_captions, f"Google Cloud TTS ({voice_name})"


def synthesize_v2_audio(
    script_plan: Dict[str, Any],
    work_dir: Path,
    fps: int = 30,
    speaker: str = "shubh",
    pace: float = 1.06,
    edit_profile: Optional[Dict[str, Any]] = None,
    voice_name: str = "",
) -> Dict[str, Any]:
    # Hard-disable quota-exhausted / banned paid providers in default flow
    _SARVAM_TTS_OUT_OF_CREDITS = True
    api_key = (os.getenv("SARVAM_API_KEY") or "").strip() if os.getenv("FORCE_PAID_SARVAM") == "1" else ""
    g_keys = get_gemini_keys("tts")
    el_key = (os.getenv("ELEVENLABS_API_KEY") or "").strip() if os.getenv("FORCE_PAID_ELEVENLABS") == "1" else ""
    if not api_key and not el_key and not g_keys:
        print("[V12-Voice] Running in 0-cost Edge Neural fallback mode.")

    work_dir.mkdir(parents=True, exist_ok=True)
    beats = [b for b in (script_plan.get("beats") or []) if isinstance(b, dict)]
    if not beats:
        raise ValueError("synthesize_v2_audio received no valid beat dicts")
    endpoint = "https://api.sarvam.ai/text-to-speech"
    tts_provider_label = "Sarvam Bulbul v3"

    voice_raw: Optional[np.ndarray] = None
    beat_timings: List[Dict[str, Any]] = []
    all_captions: List[Dict[str, Any]] = []

    with httpx.Client(timeout=httpx.Timeout(75.0, connect=12.0)) as client:
        # 1. Try Sarvam Bulbul v3 first if user has Sarvam credits
        if api_key and not _SARVAM_TTS_OUT_OF_CREDITS:
            beat_audio_parts: List[np.ndarray] = []
            gap_samples = int(SAMPLE_RATE * 0.07)
            cursor_sec = 0.0
            sarvam_ok = True
            for idx, b in enumerate(beats):
                tts_text = str(b.get("tts_devanagari") or b.get("caption_text") or "").strip()
                if not tts_text.endswith(("।", "?", "!", ".")):
                    tts_text += "।"
                payload = {
                    "inputs": [tts_text[:480]],
                    "target_language_code": "hi-IN",
                    "speaker": speaker,
                    "model": "bulbul:v3",
                    "pace": pace,
                }
                resp = client.post(
                    endpoint,
                    headers={"api-subscription-key": api_key, "Content-Type": "application/json"},
                    json=payload,
                )
                if resp.status_code == 200:
                    dj = resp.json()
                    audios = dj.get("audios") or ([dj["audio"]] if dj.get("audio") else [])
                    if audios:
                        pcm = _trim_silence(_wav_bytes_to_pcm44k(base64.b64decode(audios[0]), work_dir, idx + 1), pad_ms=50)
                        beat_dur = pcm.size / float(SAMPLE_RATE)
                        start_sec = cursor_sec
                        end_sec = start_sec + beat_dur
                        sf = int(round(start_sec * fps))
                        ef = max(sf + 12, int(round(end_sec * fps)))
                        beat_audio_parts.append(pcm)
                        if idx < len(beats) - 1:
                            beat_audio_parts.append(np.zeros(gap_samples, dtype=np.float32))
                            cursor_sec = end_sec + (gap_samples / float(SAMPLE_RATE))
                        else:
                            beat_audio_parts.append(np.zeros(int(SAMPLE_RATE * 0.10), dtype=np.float32))
                            cursor_sec = end_sec + 0.10
                        beat_timings.append({
                            "beat_id": _beat_id_of(b, idx),
                            "archetype": b.get("archetype", "real_photo"),
                            "start_sec": round(start_sec, 3),
                            "end_sec": round(end_sec, 3),
                            "start_frame": sf,
                            "end_frame": ef,
                            "duration_frames": max(12, ef - sf),
                        })
                        all_captions.extend(_build_beat_captions(_caption_text_of(b), start_sec, end_sec, fps=fps))
                        continue
                elif resp.status_code == 402:
                    _SARVAM_TTS_OUT_OF_CREDITS = True
                    print("[V2-Voice] Sarvam HTTP 402 (no credits) -> switching to 1-Shot Gemini Neural TTS (10x quota saver)!")
                    sarvam_ok = False
                    break
                elif not g_keys:
                    raise RuntimeError(f"Sarvam Bulbul v3 HTTP {resp.status_code} on beat {idx + 1}: {resp.text[:220]}")
                else:
                    sarvam_ok = False
                    break
            if sarvam_ok and beat_audio_parts:
                voice_raw = np.concatenate(beat_audio_parts)
            else:
                beat_timings = []
                all_captions = []

        # 2. Tier 1B: Official Google Cloud TTS (hi-IN-Neural2-B, if GOOGLE_CLOUD_TTS_KEY configured)
        if voice_raw is None:
            gc_res = _synthesize_all_google_cloud_tts(client, beats, work_dir, fps, speaker, pace)
            if gc_res is not None:
                voice_raw, beat_timings, all_captions, tts_provider_label = gc_res

        # 3. Tier 2 (PRIMARY GOOGLE VOICE): 1-Shot Google Gemini Neural TTS (Crisp Devanagari Indian Male Voice!)
        if voice_raw is None and g_keys:
            try:
                voice_raw, beat_timings, all_captions, tts_provider_label = _synthesize_all_gemini_single_shot(
                    client, beats, work_dir, fps, speaker, pace, voice_name=voice_name
                )
            except Exception as _gem_tts_exc:
                print(f"[V2-Voice WARN] Gemini Neural TTS failed ({_gem_tts_exc}) -> trying backup providers...")
                voice_raw = None

        # 4. Tier 3: ElevenLabs disabled unless FORCE_PAID_ELEVENLABS=1
        if voice_raw is None and el_key:
            el_res = _synthesize_all_elevenlabs(client, beats, work_dir, fps, speaker)
            if el_res is not None:
                voice_raw, beat_timings, all_captions, tts_provider_label = el_res

        # 5. Tier 4 Emergency Fallback ONLY: Microsoft Edge hi-IN-MadhurNeural (Devanagari Hindi, never English gibberish!)
        if voice_raw is None:
            ed_res = _synthesize_all_edge_neural(beats, work_dir, fps, speaker, pace)
            if ed_res is not None:
                voice_raw, beat_timings, all_captions, tts_provider_label = ed_res
            else:
                raise RuntimeError("All TTS providers (Sarvam, Google Cloud, Gemini TTS, Edge Madhur) failed!")

    total_dur = voice_raw.size / float(SAMPLE_RATE)
    HARD_MAX_SHORT_SEC = 58.0
    ENDING_TAIL_SEC = 1.15  # smooth BGM exhale fade instead of abrupt stop

    # Only gently tighten excessive dead silence (>0.50s -> 0.32s) if raw clip threatens the 58s Shorts cap
    if total_dur + ENDING_TAIL_SEC > 56.5 and beat_timings:
        win = int(SAMPLE_RATE * 0.02)
        n_w = voice_raw.size // win
        if n_w > 10:
            blocks = voice_raw[: n_w * win].reshape(n_w, win)
            rms = np.sqrt(np.mean(blocks ** 2, axis=1))
            quiet = rms < max(0.007, float(np.percentile(rms, 92)) * 0.032)
            keep_chunks: List[np.ndarray] = []
            q_run = 0
            max_q = 16  # keep natural 320ms breaths
            for wi in range(n_w):
                if quiet[wi]:
                    q_run += 1
                    if q_run <= max_q:
                        keep_chunks.append(blocks[wi])
                else:
                    q_run = 0
                    keep_chunks.append(blocks[wi])
            compact = np.concatenate(keep_chunks) if keep_chunks else voice_raw
            if compact.size < int(voice_raw.size * 0.98) and compact.size > SAMPLE_RATE * 15:
                ratio_c = compact.size / float(voice_raw.size)
                voice_raw = compact
                total_dur = voice_raw.size / float(SAMPLE_RATE)
                for bt in beat_timings:
                    bt["start_sec"] = round(bt["start_sec"] * ratio_c, 3)
                    bt["end_sec"] = round(bt["end_sec"] * ratio_c, 3)
                    bt["start_frame"] = int(round(bt["start_sec"] * fps))
                    bt["end_frame"] = max(bt["start_frame"] + 10, int(round(bt["end_sec"] * fps)))
                for seg in all_captions:
                    seg["startFrame"] = int(round(seg["startFrame"] * ratio_c))
                    seg["endFrame"] = max(seg["startFrame"] + 4, int(round(seg["endFrame"] * ratio_c)))
                    for wd in seg["words"]:
                        wd["startFrame"] = int(round(wd["startFrame"] * ratio_c))
                        wd["endFrame"] = max(wd["startFrame"] + 2, int(round(wd["endFrame"] * ratio_c)))
                print(f"[V12-Voice] Tightened internal dead silences -> {total_dur:.2f}s")

    if total_dur + ENDING_TAIL_SEC > HARD_MAX_SHORT_SEC - 0.3:
        speed_scale = min(1.10, (total_dur + ENDING_TAIL_SEC) / 55.8)
        tmp_slow = work_dir / "v2_pre_clamp.wav"
        _write_wav(tmp_slow, voice_raw)
        ff_c = find_ffmpeg()
        r_sp = subprocess.run(
            [ff_c, "-y", "-i", str(tmp_slow), "-af", f"atempo={speed_scale:.5f}", "-ar", str(SAMPLE_RATE), "-ac", "1", "-f", "s16le", "pipe:1"],
            capture_output=True,
        )
        tmp_slow.unlink(missing_ok=True)
        if r_sp.returncode == 0 and r_sp.stdout:
            voice_raw = np.frombuffer(r_sp.stdout, dtype=np.int16).astype(np.float32) / 32768.0
            total_dur = voice_raw.size / float(SAMPLE_RATE)
            inv = 1.0 / speed_scale
            for bt in beat_timings:
                bt["start_sec"] = round(bt["start_sec"] * inv, 3)
                bt["end_sec"] = round(bt["end_sec"] * inv, 3)
                bt["start_frame"] = int(round(bt["start_sec"] * fps))
                bt["end_frame"] = max(bt["start_frame"] + 10, int(round(bt["end_sec"] * fps)))
            for seg in all_captions:
                seg["startFrame"] = int(round(seg["startFrame"] * inv))
                seg["endFrame"] = max(seg["startFrame"] + 4, int(round(seg["endFrame"] * inv)))
                for wd in seg["words"]:
                    wd["startFrame"] = int(round(wd["startFrame"] * inv))
                    wd["endFrame"] = max(wd["startFrame"] + 2, int(round(wd["endFrame"] * inv)))
            print(f"[V12-Voice] Applied strict Shorts pacing clamp ({speed_scale:.3f}x -> {total_dur:.2f}s)")

    # Hard cap total post-mix duration strictly <= 58.0s (accounting for tail)
    max_voice_samples = int(SAMPLE_RATE * (HARD_MAX_SHORT_SEC - 0.15))
    if voice_raw.size > max_voice_samples:
        print(f"[V12-Voice WARN] Audio still {voice_raw.size/SAMPLE_RATE:.2f}s > 57.85s after tempo clamp -> trimming trailing silence/tail")
        voice_raw = voice_raw[:max_voice_samples]
        total_dur = voice_raw.size / float(SAMPLE_RATE)

    tail_sec = min(ENDING_TAIL_SEC, max(0.05, HARD_MAX_SHORT_SEC - total_dur - 0.05))
    voice_raw = np.concatenate([voice_raw, np.zeros(int(SAMPLE_RATE * tail_sec), dtype=np.float32)])
    total_dur = voice_raw.size / float(SAMPLE_RATE)
    total_frames = int(math.floor(min(HARD_MAX_SHORT_SEC, total_dur) * fps))

    for i in range(len(beat_timings) - 1):
        beat_timings[i]["end_frame"] = beat_timings[i + 1]["start_frame"]
        beat_timings[i]["duration_frames"] = max(12, beat_timings[i]["end_frame"] - beat_timings[i]["start_frame"])
    if beat_timings:
        beat_timings[-1]["end_frame"] = total_frames
        beat_timings[-1]["duration_frames"] = max(12, total_frames - beat_timings[-1]["start_frame"])

    voice_raw_path = work_dir / "v2_voice_raw.wav"
    voice_norm_path = work_dir / "v2_voice_norm.wav"
    sfx_path = work_dir / "v2_sfx_bed.wav"
    master_mix_path = work_dir / "v2_master_mix.wav"

    # Ultra-subtle (-54dB) warm studio room-tone eliminates sterile digital zero-silence fingerprint
    _rt_rng = np.random.default_rng(108)
    _rt_raw = _rt_rng.normal(0.0, 0.0016, voice_raw.size).astype(np.float32)
    _rt_warm = np.convolve(_rt_raw, np.ones(12, dtype=np.float32) / 12.0, mode="same")
    voice_raw = np.clip(voice_raw + _rt_warm, -0.98, 0.98).astype(np.float32)
    _write_wav(voice_raw_path, voice_raw)
    sfx_bed = _generate_sfx_and_bed(voice_raw.size, beat_timings, voice_samples=voice_raw, edit_profile=edit_profile)
    _write_wav(sfx_path, sfx_bed)

    ff = find_ffmpeg()
    subprocess.run(
        [
            ff, "-y", "-i", str(voice_raw_path),
            "-af", "highpass=f=75,equalizer=f=185:t=q:w=1.0:g=1.8,equalizer=f=3800:t=q:w=1.4:g=-1.2,equalizer=f=6800:t=q:w=1.6:g=-0.8,lowpass=f=14500,acompressor=threshold=-20dB:ratio=2.0:attack=18:release=180,loudnorm=I=-14:TP=-1.5:LRA=10",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(voice_norm_path),
        ],
        capture_output=True,
        check=True,
    )
    try:
        subprocess.run(
            [
                ff, "-y",
                "-i", str(voice_norm_path),
                "-i", str(sfx_path),
                "-filter_complex", "[0:a]asplit=2[v_main][v_sc];[1:a][v_sc]sidechaincompress=threshold=0.055:ratio=2.2:attack=60:release=520:makeup=1.0[s_duck];[v_main]volume=1.0[vm];[s_duck]volume=0.80[sd];[vm][sd]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[out]",
                "-map", "[out]",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(master_mix_path),
            ],
            capture_output=True,
            check=True,
        )
    except subprocess.CalledProcessError as duck_err:
        print(f"[V2-Voice WARN] sidechaincompress failed ({duck_err.returncode}) -> using static gentle bed fallback")
        subprocess.run(
            [
                ff, "-y",
                "-i", str(voice_norm_path),
                "-i", str(sfx_path),
                "-filter_complex", "[0:a]volume=1.0[vm];[1:a]volume=0.35[sd];[vm][sd]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[out]",
                "-map", "[out]",
                "-ar", str(SAMPLE_RATE), "-ac", "2", "-c:a", "pcm_s16le", str(master_mix_path),
            ],
            capture_output=True,
            check=True,
        )

    print(f"[V2-Voice] Synthesized {len(beats)} beats via {tts_provider_label} ({total_dur:.2f}s, {total_frames} frames, {len(all_captions)} caption pills)")
    return {
        "master_audio_path": str(master_mix_path),
        "voice_only_path": str(voice_norm_path),
        "duration_sec": round(total_dur, 3),
        "total_frames": total_frames,
        "beat_timings": beat_timings,
        "captions": all_captions,
        "tts_provider": tts_provider_label,
        "sarvam_fallback_triggered": bool(_SARVAM_TTS_OUT_OF_CREDITS),
    }
