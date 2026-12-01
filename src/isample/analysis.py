"""Tempo and key estimates. Any failure returns None so the filename part is omitted."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

SR = 22050
HOP = 256  # finer than librosa's default 512, so tempo bins land near whole BPMs
SILENCE_RMS = 1e-4

MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def _load(path: Path) -> np.ndarray | None:
    import librosa

    y, _ = librosa.load(str(path), sr=SR, mono=True)
    if y.size == 0 or float(librosa.feature.rms(y=y).max()) < SILENCE_RMS:
        return None
    return y


def estimate_tempo(path: Path) -> int | None:
    try:
        import librosa

        y = _load(path)
        if y is None:
            return None
        env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP)
        tempo, _ = librosa.beat.beat_track(onset_envelope=env, sr=SR, hop_length=HOP)
        bpm = float(np.atleast_1d(tempo)[0])
        return round(bpm) if bpm > 0 else None
    except Exception:
        log.exception("tempo estimation failed for %s", path)
        return None


def estimate_key(path: Path) -> str | None:
    """Krumhansl–Schmuckler: correlate mean chroma with rotated major/minor profiles."""
    try:
        import librosa

        y = _load(path)
        if y is None:
            return None
        chroma = librosa.feature.chroma_cqt(y=y, sr=SR).mean(axis=1)
        if not np.any(chroma):
            return None
        best: tuple[float, str] | None = None
        for i in range(12):
            for profile, mode in ((MAJOR, "maj"), (MINOR, "min")):
                r = float(np.corrcoef(chroma, np.roll(profile, i))[0, 1])
                if best is None or r > best[0]:
                    best = (r, NOTES[i] + mode)
        return best[1] if best else None
    except Exception:
        log.exception("key estimation failed for %s", path)
        return None
