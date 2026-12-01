"""Instrument-aware monophonic transcription. Not a polyphonic or exact-score model."""
import numpy as np
RANGES = {"violin": (55, 100), "bass": (24, 67), "saxophone": (43, 91), "voice": (36, 88), "trumpet": (48, 91), "clarinet": (50, 96), "bassoon": (34, 79)}

def mono_notes(path, instrument):
    import librosa
    from scipy.ndimage import median_filter
    if instrument not in RANGES:
        raise ValueError("Monophonic tracker requires a supported named instrument")
    y, sr = librosa.load(path, sr=22050, mono=True)
    lo, hi = RANGES[instrument]
    frame = 4096 if instrument == "bass" else 2048
    hop = 220
    f0, voiced, probability = librosa.pyin(y, fmin=librosa.midi_to_hz(lo),
        fmax=librosa.midi_to_hz(hi), sr=sr, frame_length=frame, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=frame, hop_length=hop)[0]
    n = min(len(f0),len(rms))
    threshold = max(1e-4, float(np.max(rms))*0.035)
    valid = voiced[:n] & np.isfinite(f0[:n]) & (probability[:n] >= .15) & (rms[:n] >= threshold)
    pitch = np.full(n,-1,dtype=int)
    pitch[valid] = np.rint(librosa.hz_to_midi(f0[:n][valid])).astype(int)
    # Median filter suppresses very short pitch excursions, including vibrato.
    pitch = median_filter(pitch, size=7, mode="nearest")
    events=[]
    i=0
    while i<n:
        j=i+1
        while j<n and pitch[j]==pitch[i]: j+=1
        start=max(0,(i-.5)*hop/sr)
        end=min(len(y)/sr,(j-.5)*hop/sr)
        if pitch[i]>=0 and end-start>=.09:
            amplitude=float(np.clip(np.mean(rms[i:j])/max(float(np.max(rms)),1e-8),.05,1))
            if events and events[-1][2]==int(pitch[i]) and start-events[-1][1]<=.09:
                prev=events[-1]; events[-1]=(prev[0],end,prev[2],max(prev[3],amplitude))
            else: events.append((start,end,int(pitch[i]),amplitude))
        i=j
    return events

def percussion_events(path):
    import librosa
    y,sr=librosa.load(path,sr=22050,mono=True)
    if not len(y) or np.max(np.abs(y))<1e-5: return []
    frames=librosa.onset.onset_detect(y=y,sr=sr,hop_length=256)
    return [{"start_seconds":float(t),"instrument":"unclassified_percussion"}
            for t in librosa.frames_to_time(frames,sr=sr,hop_length=256)]
