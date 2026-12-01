import json, tempfile, time, subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from engine import process, Mega53, RATE
import sys
import librosa

root=Path("/tmp/jenlow-separation")
root.mkdir(exist_ok=True)
# Real, independently available voice + piano audio and a known synthetic
# bowed-string-like signal. This is a stress fixture, not real violin ground truth.
voice,_=librosa.load("/tmp/vocadito_10.wav",sr=RATE,mono=True,duration=4)
piano,_=librosa.load(librosa.example("brahms"),sr=RATE,mono=True,duration=4)
n=min(len(voice),len(piano),4*RATE)
t=np.arange(n)/RATE
phase=2*np.pi*440*t+.3*np.sin(2*np.pi*5*t)
violin=sum(np.sin(k*phase)/k for k in range(1,8))
refs={"voice":voice[:n],"piano":piano[:n],"violin":violin}
for k,v in refs.items(): refs[k]=.22*v/max(np.max(np.abs(v)),1e-8)
mix=sum(refs.values())
sf.write(root/"mix.wav",np.column_stack([mix,mix]),RATE,subtype="FLOAT")
backend=Mega53("/tmp/MSST","/tmp/mega-models",sys.executable,"cpu")
start=time.monotonic()
r=process(root/"mix.wav",root/"stems","separate",backend)
metrics={}
for name,ref in refs.items():
    out,sr=sf.read(root/"stems"/(name+".wav"),always_2d=True)
    pred=out.mean(axis=1)
    def sisdr(estimate):
        a=np.dot(estimate,ref)/(np.dot(ref,ref)+1e-12)
        target=a*ref
        return float(10*np.log10((np.dot(target,target)+1e-12)/(np.dot(estimate-target,estimate-target)+1e-12)))
    metrics[name]={"si_sdr_db":sisdr(pred),"mixture_si_sdr_db":sisdr(mix),"rms":r["stems"][name]["rms"]}
print("SEPARATION_AUDIT",json.dumps({"elapsed":time.monotonic()-start,"metrics":metrics,"device":"CPU","fixture":"real vocal, piano and synthesized bowed-string-like signal"}),flush=True)
