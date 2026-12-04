"""Independent real reference benchmark. No simulated inference."""
import json, sys, tempfile, time
from pathlib import Path
import numpy as np
import soundfile as sf
import librosa
from engine import process, Mega53, RATE, transcribe, normalize
from notation import clock, combine
from residual import candidate

root=Path("/tmp/jenlow-audit")
samples=Path("/tmp/jenlow-samples")
root.mkdir(exist_ok=True)
backend=Mega53("/tmp/MSST","/tmp/mega-models",sys.executable,"cpu")
def load(path):
    y,_=librosa.load(path,sr=RATE,mono=False)
    return np.column_stack([y,y]) if y.ndim==1 else y.T
def sdr(estimate, ref):
    x=estimate.reshape(-1).astype("float64")
    y=ref.reshape(-1).astype("float64")
    if len(x)!=len(y) or np.linalg.norm(y)<1e-8:return None
    target=np.dot(x,y)/(np.dot(y,y)+1e-12)*y
    return float(10*np.log10((np.dot(target,target)+1e-12)/(np.dot(x-target,x-target)+1e-12)))
def write(path,a): sf.write(path,a,RATE,subtype="FLOAT")
def evaluate(mode):
    if mode=="jazz":
        names=["bass","piano","drums","saxophone","trumpet"]
        refs={k:load(samples/(k+".mp3")) for k in names}
        # Pick an 8s window with all five sources active, by max-min energy
        # normalized to each stem's peak window energy. No output-aware selection.
        full=load(samples/"mixture.mp3")
        size=8*RATE
        n=min(len(full),*(len(v) for v in refs.values()))
        starts=list(range(0,n-size+1,2*RATE))
        if not starts:raise ValueError("Not enough source audio")
        energies=np.array([[np.mean(v[i:i+size]**2) for i in starts] for v in refs.values()])
        score=np.min(energies/(np.max(energies,axis=1,keepdims=True)+1e-12),axis=0)
        start=starts[int(np.argmax(score))]
        refs={k:v[start:start+size] for k,v in refs.items()}
        mix=full[start:start+size]
        print("SOURCE_SELECTION",json.dumps({"source":"JazzSAMBA Blue Bossa preferred take preview","start_seconds":start/RATE,"duration":size/RATE,"relative_minimum_activity":float(max(score)),"reference_sum_si_sdr":sdr(sum(refs.values()),mix)}),flush=True)
    else:
        names=["voice","piano","violin"]
        voice=load(samples/"voice.wav")
        piano=load(librosa.example("pistachio"))
        violin=load(samples/"violin.wav")
        n=min(len(voice),len(piano),len(violin),4*RATE)
        refs={k:v[:n]*.22/max(np.max(np.abs(v[:n])),1e-8) for k,v in zip(names,[voice,piano,violin])}
        mix=sum(refs.values())
    mixpath=root/(mode+".wav");write(mixpath,mix)
    out=root/(mode+"-stems")
    t=time.monotonic()
    report=process(mixpath,out,"separate",backend,requested=names)
    elapsed=time.monotonic()-t
    metrics={}
    for name in names:
        y=load(out/(name+".wav"))
        before=sdr(mix,refs[name]); after=sdr(y,refs[name])
        metrics[name]={"before":before,"after":after,"gain":after-before,"frames":len(y)}
    if mode=="trio":
        path=root/"violin-residual.wav"
        candidate(mixpath,[out/"voice.wav",out/"piano.wav"],path)
        score=sdr(load(path),refs["violin"])
        metrics["violin_residual_candidate"]={"after":score,"gain":score-metrics["violin"]["before"],"warning":"valid only for explicitly closed three-source fixture"}
    print("BAND_SEPARATION_AUDIT",json.dumps({"mode":mode,"seconds":elapsed,"metrics":metrics}),flush=True)
    # Analyze the real mix, not the independent stem references.
    a=process(mixpath,root/(mode+"-analysis"),"analyze")
    chart=json.loads((root/(mode+"-analysis")/"chords.json").read_text())
    print("BAND_ANALYSIS",json.dumps({"mode":mode,"analysis":a["analysis"],"chords":chart["segments"]}),flush=True)
    notes_dir=root/(mode+"-notes");notes_dir.mkdir()
    entries={}
    bpm=a["analysis"]["tempo_bpm"];ref=clock(bpm if bpm and 20<=bpm<=300 else None)
    for name in names:
        try:
            r=transcribe(out/(name+".wav"),notes_dir,True,ref,name)
            if "notes" in r:entries[name]=r
            print("BAND_TRANSCRIPTION",json.dumps({"mode":mode,"instrument":name,**r}),flush=True)
        except Exception as e:
            print("BAND_TRANSCRIPTION",json.dumps({"mode":mode,"instrument":name,"error":repr(e)}),flush=True)
    if entries:
        try: print("BAND_COMBINED",json.dumps(combine(notes_dir,entries,ref,True)),flush=True)
        except Exception as e: print("BAND_COMBINED",json.dumps({"error":repr(e)}),flush=True)

evaluate(sys.argv[1])
