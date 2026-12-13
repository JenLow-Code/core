"""Candidate reconstruction for a known, exclusive ensemble only."""
from pathlib import Path
import numpy as np
import soundfile as sf

def candidate(mix, others, output):
    """Residual is all unaccounted sound, never an identified instrument by itself."""
    x,sr=sf.read(mix,always_2d=True,dtype="float32")
    for item in others:
        y, rate=sf.read(item,always_2d=True,dtype="float32")
        if rate!=sr or y.shape!=x.shape: raise ValueError("Timeline mismatch")
        x-=y
    sf.write(output,x,sr,subtype="FLOAT")
    return {"file":Path(output).name,"method":"exclusive_ensemble_residual",
            "warning":"Contains all unaccounted sources, leakage, reverberation and model error.",
            "needs_review":True}


def drum_component_candidate(raw, output):
    """Sum explicit kit heads; ride/crash may be missing, heads may overlap."""
    raw=Path(raw)
    total=None;rate=None
    for name in ("kick","snare","hh","toms"):
        y,sr=sf.read(raw/(name+".wav"),always_2d=True,dtype="float32")
        if not np.isfinite(y).all():raise ValueError("Invalid drum component")
        if total is None:total=y.copy();rate=sr
        elif total.shape!=y.shape or rate!=sr:raise ValueError("Drum component timeline mismatch")
        else:total+=y
    sf.write(output,total,rate,subtype="FLOAT")
    return {"file":Path(output).name,"method":"partial_kit_component_sum",
            "warning":"Kick, snare, hi-hat and toms only; cymbals may be missing and components may overlap.",
            "needs_review":True}
