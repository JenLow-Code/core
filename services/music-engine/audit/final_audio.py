"""Final validation, 3 independent recordings x normal/reversed time. No mocks."""
import json,sys,time,subprocess
from pathlib import Path
import numpy as np
import librosa,soundfile as sf
from engine import process,Mega53,RATE,analyze,transcribe
from chords import recognize
from notation import clock,combine
from residual import candidate
from scipy.signal import correlate
import pretty_midi
mode,direction=sys.argv[1:]
src=Path("/tmp/music-fixture")
root=Path("/tmp/final-music");root.mkdir()
names=["violin","saxophone","clarinet","bassoon"] if mode=="bach" else ["bass","piano","drums","saxophone","trumpet"]
ext="wav" if mode=="bach" else "mp3"
def load(p):
    y,_=librosa.load(p,sr=RATE,mono=False)
    return np.column_stack([y,y]) if y.ndim==1 else y.T
def log(stage,**data):print("FINAL_AUDIO",json.dumps({"song":mode,"direction":direction,"stage":stage,**data},allow_nan=False),flush=True)
def sdr(x,y):
    x=x.reshape(-1).astype("float64");y=y.reshape(-1).astype("float64")
    if np.linalg.norm(y)<1e-8:return None
    t=np.dot(x,y)/(np.dot(y,y)+1e-12)*y
    return float(10*np.log10((np.dot(t,t)+1e-12)/(np.dot(x-t,x-t)+1e-12)))
full=load(src/("mixture."+ext))
refs={k:load(src/(k+"."+ext)) for k in names}
n=min(len(full),*(len(v) for v in refs.values()))
size=8*RATE
if mode=="bach": start=2*RATE
elif mode=="blue":start=36*RATE
else:
    starts=list(range(0,n-size+1,2*RATE))
    e=np.array([[np.mean(v[i:i+size]**2) for i in starts] for v in refs.values()])
    start=starts[int(np.argmax(np.min(e/(e.max(axis=1,keepdims=True)+1e-12),axis=0)))]
mix=full[start:start+size];refs={k:v[start:start+size] for k,v in refs.items()}
if direction=="reverse":
    mix=mix[::-1].copy();refs={k:v[::-1].copy() for k,v in refs.items()}
assert all(v.shape==mix.shape for v in refs.values())
path=root/"mix.wav";sf.write(path,mix,RATE,subtype="FLOAT")
log("source",offset=start/RATE,seconds=len(mix)/RATE,reference_sum_sdr=sdr(sum(refs.values()),mix))
try:
    t=time.monotonic();r=process(path,root/"stems","separate",Mega53("/tmp/MSST","/tmp/mega-models",sys.executable,"cpu"),requested=names,drum_components="drums" in names,exclusive_residual="drums" if "drums" in names else None)
    pred={k:load(root/"stems"/(k+".wav")) for k in names}
    metrics={k:{"sdr":sdr(pred[k],refs[k]),"mix_sdr":sdr(mix,refs[k]),"frames":len(pred[k])} for k in names}
    alternatives={k:sdr(load(root/"stems"/v["file"]),refs["drums"]) for k,v in r.get("alternative_stems",{}).items()}
    log("separation",status="executed",metrics=metrics,alternatives=alternatives,runtime_seconds=time.monotonic()-t)
except Exception as e:
    log("separation",status="failed",error=repr(e));pred={}
try:
    a=analyze(path);log("analysis",status="executed",tempo=a["tempo_bpm"],key=a["key"],beats=len(a["beats_seconds"]))
except Exception as e:log("analysis",status="failed",error=repr(e));a={"tempo_bpm":None,"beats_seconds":[]}
try:
    chart=recognize(path,a["beats_seconds"])
    for kind,ch in [("mix",chart)]:
        ss=ch["segments"];log("chords",status="executed",source=kind,windows=len(ss),no_chord=sum(x["label"]=="N" for x in ss),ambiguous=sum(x["ambiguous"] for x in ss),multiple=sum(len(x.get("candidates",[]))>1 for x in ss))
    if "bass" in pred and "piano" in pred:
        acc=root/"acc.wav";sf.write(acc,pred["bass"]+pred["piano"],RATE,subtype="FLOAT")
        ch=recognize(acc,a["beats_seconds"],bass_path=root/"stems"/"bass.wav")
        ss=ch["segments"];log("chords",status="executed",source="estimated_accompaniment",windows=len(ss),no_chord=sum(x["label"]=="N" for x in ss),ambiguous=sum(x["ambiguous"] for x in ss),multiple=sum(len(x.get("candidates",[]))>1 for x in ss))
    if mode!="bach":
        # Verify preview offset against full audio before mapping written chord annotations.
        preview=librosa.load(src/"mixture.mp3",sr=2000,mono=True)[0]
        entire=librosa.load(src/"full.mp3",sr=2000,mono=True)[0]
        probe=preview[20000:40000];corr=correlate(entire,probe,mode="valid",method="fft")
        energy=np.r_[0,np.cumsum(entire.astype("float64")**2)]
        corr/=np.sqrt(np.maximum(energy[len(probe):]-energy[:-len(probe)],1e-12))*np.linalg.norm(probe)
        offset=int(np.argmax(corr))/2000-10
        if corr.max()<.8:raise ValueError("Unverified annotation alignment")
        ann=json.loads((src/"annotations.json").read_text())["chords"]
        for kind,cc in [("mix",chart)]+([("estimated_accompaniment",ch)] if "bass" in pred and "piano" in pred else []):
            total=top=alternatives=0
            for x in cc["segments"]:
                mid=(x["start_seconds"]+x["end_seconds"])/2
                t=start/RATE+offset+(size/RATE-mid if direction=="reverse" else mid)
                g=next((v for v in ann if float(v["start_time"])<=t<float(v["end_time"])),None)
                if g is None:continue
                expected=g["chord"].split("/")[0].replace("-","m").replace("M7","maj7")
                total+=1;top+=x["label"]==expected;alternatives+=expected in [v["label"] for v in x.get("candidates",[])]
            log("chord_reference",source=kind,total=total,top1=top,topk=alternatives,alignment=float(corr.max()))
except Exception as e:log("chords",status="failed",error=repr(e))
out=root/"notes";out.mkdir();entries={}
bpm=a["tempo_bpm"];ref=clock(bpm if bpm and 20<=bpm<=300 else None)
for k in names:
    if k not in pred:continue
    try:
        r=transcribe(root/"stems"/(k+".wav"),out,True,ref,k)
        if "notes" in r:entries[k]=r
        log("transcription",status="executed",instrument=k,notes=r.get("note_count"),onsets=r.get("onset_count"),midi=bool(r.get("midi")),xml=bool(r.get("musicxml")))
    except Exception as e:log("transcription",status="failed",instrument=k,error=repr(e))
try:
    if not entries:raise ValueError("No pitched transcriptions")
    r=combine(out,entries,ref,True)
    m=pretty_midi.PrettyMIDI(str(out/r["midi"]))
    log("notation",status="executed",parts=len(m.instruments),notes=sum(len(i.notes) for i in m.instruments),xml=bool(r.get("musicxml")))
    # Render the actual combined MIDI (not the original waveform).
    wav=root/"reconstructed.wav"
    subprocess.run(["fluidsynth","-ni","/usr/share/sounds/sf2/FluidR3_GM.sf2",str(out/r["midi"]),"-F",str(wav),"-r","44100"],check=True,timeout=60,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    info=sf.info(wav);log("reverse_playback",status="executed",frames=info.frames,rate=info.samplerate)
except Exception as e:log("notation_or_playback",status="failed",error=repr(e))
