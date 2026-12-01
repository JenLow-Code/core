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
