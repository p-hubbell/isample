from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

from isample.analysis import estimate_key, estimate_tempo

SR = 44100
CHORDS = {  # MIDI notes; bass an octave below the root is added
    "C": [60, 64, 67], "F": [65, 69, 72], "G7": [67, 71, 74, 77],
    "Am": [57, 60, 64], "Dm": [62, 65, 69], "E": [64, 68, 71],
}


def _tone(notes: list[int], seconds: float) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    y = np.zeros_like(t)
    for m in notes + [notes[0] - 12]:
        f = 440.0 * 2 ** ((m - 69) / 12)
        for h, a in ((1, 1.0), (2, 0.4), (3, 0.2)):
            y += a * np.sin(2 * np.pi * f * h * t)
    env = np.minimum(1, np.minimum(t / 0.02, (seconds - t) / 0.05))
    return y * env


def write_chords(tmp_path: Path, names: list[str]) -> Path:
    tonic = names[0]
    seq = [_tone(CHORDS[n], 4.0 if n == tonic else 2.0) for n in names] * 3
    y = np.concatenate(seq)
    p = tmp_path / "chords.wav"
    sf.write(p, 0.1 * y / np.abs(y).max(), SR)
    return p


def write_clicks(tmp_path: Path, bpm: float) -> Path:
    times = np.arange(0, 20, 60 / bpm)
    y = librosa.clicks(times=times, sr=SR, length=SR * 20)
    p = tmp_path / "clicks.wav"
    sf.write(p, y, SR)
    return p


def write_silence(tmp_path: Path, seconds: float) -> Path:
    p = tmp_path / "silence.wav"
    sf.write(p, np.zeros(int(SR * seconds)), SR)
    return p


def test_click_track_tempo(tmp_path):
    assert 118 <= estimate_tempo(write_clicks(tmp_path, bpm=120)) <= 122


def test_click_track_tempo_92(tmp_path):
    assert 90 <= estimate_tempo(write_clicks(tmp_path, bpm=92)) <= 94


def test_c_major_progression(tmp_path):
    assert estimate_key(write_chords(tmp_path, ["C", "F", "G7", "C"])) == "Cmaj"


def test_a_minor_progression(tmp_path):
    assert estimate_key(write_chords(tmp_path, ["Am", "Dm", "E", "Am"])) == "Amin"


def test_silence_returns_none(tmp_path):
    p = write_silence(tmp_path, seconds=5)
    assert estimate_tempo(p) is None and estimate_key(p) is None


def test_unreadable_file_returns_none(tmp_path):
    p = tmp_path / "bad.wav"
    p.write_bytes(b"not audio")
    assert estimate_tempo(p) is None and estimate_key(p) is None
