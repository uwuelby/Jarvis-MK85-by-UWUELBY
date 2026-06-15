"""
Simple text/audio sentiment/mood heuristics for Jarvis.
This module provides lightweight fallback sentiment analysis using keyword heuristics.
If a stronger model is available later, replace `analyze_text_mood` implementation.
"""
from typing import Tuple
import re

# Basic polarity keyword lists
_POSITIVE = {"good", "great", "happy", "joy", "love", "awesome", "nice", "well", "ok", "cool", "приятно", "рад"}
_NEGATIVE = {"bad", "sad", "angry", "hate", "tired", "stressed", "worse", "terrible", "upset", "печаль", "зл"}
_TIRED = {"tired", "sleepy", "exhausted", "charchagan", "yorgun", "уставш"}


def analyze_text_mood(text: str) -> Tuple[str, float]:
    """Analyze textual transcript and return (emotion, confidence).

    Emotion values: 'positive', 'neutral', 'negative', 'tired', 'angry', 'stressed'
    """
    if not text:
        return "neutral", 0.0
    lower = text.lower()

    # simple heuristic checks
    pos_hits = sum(1 for w in _POSITIVE if w in lower)
    neg_hits = sum(1 for w in _NEGATIVE if w in lower)
    tired_hits = sum(1 for w in _TIRED if w in lower)

    if tired_hits > 0:
        return "tired", min(0.6 + 0.1 * tired_hits, 0.95)
    if neg_hits > pos_hits and neg_hits > 0:
        return "negative", min(0.5 + 0.2 * (neg_hits - pos_hits), 0.95)
    if pos_hits > neg_hits and pos_hits > 0:
        return "positive", min(0.5 + 0.15 * (pos_hits - neg_hits), 0.95)

    # prosodic clues (numbers/length)
    words = re.findall(r"\w+", lower)
    wcount = len(words)
    if wcount > 120:
        return "stressed", 0.6
    return "neutral", 0.3


def analyze_audio_file(path: str) -> Tuple[str, float]:
    """Placeholder: accept an audio file path and return estimated mood.

    Currently this extracts no audio features; it's a shim for future audio analysis.
    """
    # For now, return neutral — future: extract prosody with librosa or call Gemini
    try:
        return "neutral", 0.2
    except Exception:
        return "neutral", 0.0
