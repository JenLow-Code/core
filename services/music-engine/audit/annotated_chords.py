"""Reference-only evaluation; no inference/model training or song redistribution."""
import json,re
from pathlib import Path
import numpy as np
import librosa
import soundfile as sf
from scipy.signal import correlate
from engine import analyze
from chords import recognize
root=Path("/tmp/jenlow-chords")
sr=22050
def load(name, rate=sr):
    return librosa.load(root/name,sr=rate,mono=True)[0]
# Establish where the preview sits in the complete audio; do not assume t=0.
preview_low=load("preview.mp3",2000);full_low=load("full.mp3",2000)
probe=preview_low[10*2000:20*2000]
c=correlate(full_low,probe,mode="valid",method="fft")
energies=np.concatenate(([0.],np.cumsum(full_low.astype("float64")**2)))
norm=np.sqrt(np.maximum(energies[len(probe):]-energies[:-len(probe)],1e-12))*np.linalg.norm(probe)
c=c/norm
offset=int(np.argmax(c))/2000-10
match=float(np.max(c))
print("REFERENCE_ALIGNMENT",json.dumps({"preview_offset_seconds":offset,"correlation":match}),flush=True)
if match<.8: raise RuntimeError("Reference timeline alignment not verified")
start=36;end=44
source=load("preview.mp3")[start*sr:end*sr]
keyboard=load("piano.mp3")[start*sr:end*sr];bass=load("bass.mp3")[start*sr:end*sr]
assert source.shape==keyboard.shape==bass.shape
sf.write(root/"mix.wav",source,sr,subtype="FLOAT");sf.write(root/"bass.wav",bass,sr,subtype="FLOAT")
sf.write(root/"acc.wav",keyboard+bass,sr,subtype="FLOAT")
beats=analyze(root/"mix.wav")["beats_seconds"]
reference=json.loads((root/"annotations.json").read_text())["chords"]
def canonical(symbol):
    # Dataset uses - for minor, M7 for major seventh. Preserve slash bass
    # only in evidence; compare root/quality labels independently.
    symbol=symbol.split("/")[0].replace("-","m").replace("M7","maj7")
    return symbol
for tag,path,basspath in [("mix",root/"mix.wav",None),("reference_accompaniment",root/"acc.wav",root/"bass.wav")]:
    chart=recognize(path,beats,bass_path=basspath)
    results=[]
    for s in chart["segments"]:
        mid=(s["start_seconds"]+s["end_seconds"])/2+start+offset
        gt=next((x for x in reference if float(x["start_time"])<=mid<float(x["end_time"])),None)
        if gt is None:continue
        label=canonical(gt["chord"])
        candidates=[canonical(c["label"]) for c in s.get("candidates",[])]
        results.append({"expected":label,"predicted":s["label"],"candidates":candidates,"duration":s["end_seconds"]-s["start_seconds"],"ambiguous":s["ambiguous"]})
    total=len(results)
    duration=sum(r["duration"] for r in results)
    top1=sum(r["predicted"]==r["expected"] for r in results)
    topk=sum(r["expected"] in r["candidates"] for r in results)
    print("ANNOTATED_CHORD_AUDIT",json.dumps({"source":tag,"segments":total,"top1_matches":top1,"candidate_matches":topk,"time_weighted_top1":sum(r["duration"] for r in results if r["predicted"]==r["expected"])/duration,"time_weighted_candidates":sum(r["duration"] for r in results if r["expected"] in r["candidates"])/duration,"results":results,"note":"Exact root/quality labels; annotation midpoint, not calibrated frame-level accuracy."}),flush=True)
