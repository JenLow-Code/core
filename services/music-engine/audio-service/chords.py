"""Local time-aligned chord estimation, independent of neural stem separation."""
import numpy as np

ROOTS = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
QUALITIES = {
    "": (0, 4, 7), "m": (0, 3, 7), "dim": (0, 3, 6), "aug": (0, 4, 8),
    "sus2": (0, 2, 7), "sus4": (0, 5, 7), "7": (0, 4, 7, 10),
    "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10),
    "m7b5": (0, 3, 6, 10), "dim7": (0, 3, 6, 9),
    "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9),
    "add9": (0, 2, 4, 7), "madd9": (0, 2, 3, 7),
    "maj9": (0, 2, 4, 7, 11), "m9": (0, 2, 3, 7, 10),
    "9": (0, 2, 4, 7, 10), "7b9": (0, 1, 4, 7, 10),
    "7#9": (0, 3, 4, 7, 10), "7#11": (0, 4, 6, 7, 10),
    "13": (0, 2, 4, 7, 9, 10),
}
# Inversions and enharmonic alternatives can be indistinguishable from chroma.
# Prefer simpler chords unless the extra pitch class is clearly supported.
LABELS, TEMPLATES = [], []
for root in range(12):
    for quality, intervals in QUALITIES.items():
        template = np.zeros(12)
        template[[(root + i) % 12 for i in intervals]] = 1.0
        TEMPLATES.append(template)
        LABELS.append((root, quality))
TEMPLATES = np.asarray(TEMPLATES)
UNIT = TEMPLATES / np.linalg.norm(TEMPLATES, axis=1, keepdims=True)


def classify(chroma, rms, bass_chroma=None):
    """Return an estimated label plus similarity/margin, not calibrated confidence."""
    c = np.maximum(np.asarray(chroma, dtype=float), 0)
    if c.shape != (12,) or not np.isfinite(c).all() or rms < 1e-4 or c.max() < 1e-8:
        return {"label": "N", "similarity": 0.0, "margin": 0.0, "ambiguous": True, "selected_label": None, "review_required": True, "candidates": [], "alternatives": [], "bass_note": None}
    c /= c.max()
    if np.count_nonzero(c >= 0.30) < 3:
        return {"label": "N", "similarity": 0.0, "margin": 0.0, "ambiguous": True}
    cosine = UNIT @ (c / np.linalg.norm(c))
    missing = np.sum((c < 0.22) * TEMPLATES, axis=1)
    harmonic_scores = cosine - 0.12 * missing - 0.018 * (TEMPLATES.sum(axis=1) - 3)
    scores = harmonic_scores.copy()
    # A bass root is evidence, not proof: inversions remain ambiguous.
    bass = None
    if bass_chroma is not None:
        b = np.maximum(np.asarray(bass_chroma, dtype=float), 0)
        if b.shape == (12,) and np.isfinite(b).all() and b.max() > 0:
            b = b / b.max()
            ranked = np.sort(b)
            if ranked[-1] - ranked[-2] >= 0.30:
                bass = int(np.argmax(b))
                scores += np.array([0.06 * b[root] for root, _ in LABELS])
    # Preserve tonal ambiguity BEFORE applying the bass prior. Bass can rank a
    # candidate but cannot make an equivalent harmony uniquely correct.
    order = np.argsort(-scores, kind="stable")
    i, j = order[:2]
    root, quality = LABELS[i]
    margin = float(scores[i] - scores[j])
    sim = float(cosine[i])
    label = ROOTS[root] + quality if sim >= 0.72 and not missing[i] else "N"
    eligible = [int(k) for k in order if cosine[k] >= .72 and not missing[k]
                and (scores[i]-scores[k] < .09 or np.array_equal(TEMPLATES[i], TEMPLATES[k]))]
    candidates = []
    for k in eligible[:6]:
        r,q = LABELS[k]
        symbol = ROOTS[r]+q
        inversion = bass is not None and bass != r and TEMPLATES[k,bass] > 0
        candidates.append({"label":symbol,
            "display_label":symbol + "/" + ROOTS[bass] if inversion else symbol,
            "harmonic_score":round(float(harmonic_scores[k]),4),
            "rank_score":round(float(scores[k]),4),
            "bass_matches_root":bool(bass == r) if bass is not None else None})
    ambiguous = bool(label == "N" or margin < .035 or
                     any(k != i and (np.array_equal(TEMPLATES[k], TEMPLATES[i]) or
                     abs(harmonic_scores[i]-harmonic_scores[k]) < .035) for k in eligible))
    return {"label": label, "similarity": round(sim, 4), "margin": round(margin, 4),
            "ambiguous": ambiguous, "selected_label": None,
            "review_required": ambiguous,
            "bass_note": ROOTS[bass] if bass is not None else None,
            "candidates": candidates,
            "alternatives": [c["label"] for c in candidates if c["label"] != label]}


def boundaries(duration, beats):
    valid = sorted({float(b) for b in beats if np.isfinite(b) and 0 < b < duration})
    # Retain exact observed beat boundaries; fill very long gaps, including
    # a free-tempo introduction, rather than averaging many chord changes.
    points = [0.0] + valid + [float(duration)]
    result = [0.0]
    for end in points[1:]:
        start = result[-1]
        if end - start > 1.5 or len(valid) < 2:
            result.extend(float(x) for x in np.arange(start + 0.5, end - 1e-6, 0.5))
        result.append(end)
    return result, "beat_with_gap_fallback" if len(valid) >= 2 else "fixed_0.5_seconds"


def recognize(path, beats=(), bass_path=None):
    import librosa
    y, sr = librosa.load(path, sr=22050, mono=True)
    duration = len(y) / sr
    if not len(y) or not np.isfinite(y).all():
        raise ValueError("Invalid audio")
    edges, method = boundaries(duration, beats)
    if np.max(np.abs(y)) < 1e-4:
        return {"method": "chroma_candidates_v3", "grid": method, "duration_seconds": duration,
                "segments": [{"segment_id":"chord-000000","start_seconds": 0.0, "end_seconds": duration,
                              **classify(np.zeros(12), 0.0)}], "needs_review": True}
    hop = 512
    # Harmonic component suppresses much of the percussion; fixed zero-origin
    # frame timestamps map back to the decoded audio rather than a guessed bar.
    harmonic = librosa.effects.harmonic(y)
    chroma = librosa.feature.chroma_cqt(y=harmonic, sr=sr, hop_length=hop)
    # Octave-aware low-register pitch-class evidence (C1 to B2).
    low_source = harmonic
    if bass_path is not None:
        low_source, _ = librosa.load(bass_path, sr=sr, mono=True)
        if abs(len(low_source)-len(y))>1: raise ValueError("Bass/accompaniment timeline mismatch")
    bass = np.abs(librosa.cqt(low_source, sr=sr, hop_length=hop, fmin=librosa.note_to_hz("C1"), n_bins=36, bins_per_octave=12))
    bass = bass[:24].reshape(2, 12, -1).sum(axis=0)
    times = librosa.frames_to_time(np.arange(chroma.shape[1]), sr=sr, hop_length=hop)
    segments = []
    for start, end in zip(edges, edges[1:]):
        if end <= start:
            continue
        indices = np.flatnonzero((times >= start) & (times < end))
        if not len(indices):
            indices = [int(np.argmin(np.abs(times - (start + end) / 2)))]
        samples = y[int(start * sr):max(int(start * sr)+1, int(end * sr))]
        rms = float(np.sqrt(np.mean(samples ** 2))) if len(samples) else 0.0
        result = classify(np.mean(chroma[:, indices], axis=1), rms, np.mean(bass[:, np.minimum(indices, bass.shape[1]-1)], axis=1))
        segments.append({"segment_id": f"chord-{len(segments):06d}", "start_seconds": round(start, 6), "end_seconds": round(end, 6), **result})
    # Do not silently smooth away short or uncertain chord changes. Each
    # beat/window stays addressable by a later client.
    return {"method": "chroma_candidates_v3", "grid": method, "duration_seconds": duration,
            "segments": segments, "needs_review": True}
