"""Instrument comparison on known multitrack references, never select by oracle for release."""
import json,sys,time,os
from pathlib import Path
import numpy as np
import librosa
import soundfile as sf
from engine import Mega53, RATE, process, transcribe, analyze
from notation import clock
from chords import recognize
from residual import candidate
from feedback import review
root=Path("/tmp/jenlow-compare");root.mkdir(exist_ok=True)
samples=Path("/tmp/jenlow-samples")
mode=sys.argv[1]
def load(path):
    y,_=librosa.load(path,sr=RATE,mono=False)
    return np.column_stack([y,y]) if y.ndim==1 else y.T
def write(path,a):sf.write(path,a,RATE,subtype="FLOAT")
def sdr(estimate,ref):
    x=estimate.reshape(-1).astype("float64");y=ref.reshape(-1).astype("float64")
    if len(x)!=len(y) or np.linalg.norm(y)<1e-8:return None
    target=np.dot(x,y)/(np.dot(y,y)+1e-12)*y
    return float(10*np.log10((np.dot(target,target)+1e-12)/(np.dot(x-target,x-target)+1e-12)))
def report(name,x,ref):
    v=sdr(x,ref);print("MODEL_COMPARISON",json.dumps({"mode":mode,"candidate":name,"si_sdr_db":v,"gain_vs_mix":v-sdr(mix,ref)}),flush=True)
if mode=="bach":
    names=["violin","saxophone","clarinet","bassoon"]
    heads=names+["bowed_strings"]
    refs={k:load(samples/(k+".wav")) for k in names}
    full=load(samples/"mixture.wav");start=2*RATE
else:
    names=["bass","piano","drums","saxophone","trumpet"]
    heads=names+["kick","snare","hh","toms","brass"]
    refs={k:load(samples/(k+".mp3")) for k in names}
    full=load(samples/"mixture.mp3");start=36*RATE
n=8*RATE
refs={k:v[start:start+n] for k,v in refs.items()}
mix=full[start:start+n]
assert all(v.shape==mix.shape for v in refs.values())
mixpath=root/"mix.wav";write(mixpath,mix)
out=root/"stems"
backend=Mega53("/tmp/MSST","/tmp/mega-models",sys.executable,"cpu")
t=time.monotonic()
r=process(mixpath,out,"separate",backend,requested=heads)
print("SEPARATION_RUNTIME",json.dumps({"mode":mode,"seconds":time.monotonic()-t,"frames":n,"reference_sum_si_sdr":sdr(sum(refs.values()),mix)}),flush=True)
pred={k:load(out/(k+".wav")) for k in heads}
for k in names:report(k+"_direct",pred[k],refs[k])
if mode=="bach":
    report("violin_bowed_strings",pred["bowed_strings"],refs["violin"])
    for k in ["violin","saxophone"]:
        path=root/(k+"-residual.wav")
        candidate(mixpath,[out/(other+".wav") for other in names if other!=k],path)
        report(k+"_exclusive_quartet_residual",load(path),refs[k])
    noteout=root/"notes";noteout.mkdir()
    for k in ("violin","saxophone"):
        isolated=root/(k+".wav");write(isolated,refs[k])
        a=transcribe(isolated,noteout,True,clock(100),k)
        # Compare actual separated-track notes to clean-source inference, not human truth.
        clean=json.loads((noteout/a["notes"]).read_text())
        sepout=root/(k+"-sep");sepout.mkdir()
        b=transcribe(out/(k+".wav"),sepout,True,clock(100),k)
        separated=json.loads((sepout/b["notes"]).read_text())
        print("BACH_NOTE_AUDIT",json.dumps({"instrument":k,"clean_predicted_count":len(clean),"separated_predicted_count":len(separated),"clean_pitches":[n["midi_pitch"] for n in clean],"separated_pitches":[n["midi_pitch"] for n in separated],"accuracy":"comparison of two inferences, not ground truth annotation"}),flush=True)
else:
    report("drum_component_sum",sum(pred[k] for k in ["kick","snare","hh","toms"]),refs["drums"])
    report("trumpet_brass_head",pred["brass"],refs["trumpet"])
    for k in ["drums","trumpet"]:
        path=root/(k+"-residual.wav");candidate(mixpath,[out/(other+".wav") for other in names if other!=k],path)
        report(k+"_exclusive_quintet_residual",load(path),refs[k])
    # Same beat timeline, compare full mix, estimated accompaniment and reference
    # accompaniment. The reference accompaniment is a diagnostic upper-bound only.
    beats=analyze(mixpath)["beats_seconds"]
    for tag,audio,bass in [("mix",mix,None),("estimated_accompaniment",pred["piano"]+pred["bass"],out/"bass.wav"),("reference_accompaniment",refs["piano"]+refs["bass"],root/"reference-bass.wav")]:
        if tag=="reference_accompaniment":write(bass,refs["bass"])
        path=root/(tag+".wav");write(path,audio)
        chart=recognize(path,beats,bass_path=bass)
        seg=chart["segments"]
        print("HARMONY_COMPARISON",json.dumps({"source":tag,"total":len(seg),"no_chord":sum(s["label"]=="N" for s in seg),"ambiguous":sum(s["ambiguous"] for s in seg),"multiple_candidates":sum(len(s.get("candidates",[]))>1 for s in seg),"labels":[s["label"] for s in seg],"notes":"No time-aligned chord labels scored; coverage is not accuracy"}),flush=True)
        if tag=="estimated_accompaniment":
            multi=next((s for s in seg if len(s.get("candidates",[]))>1),None)
            if multi:print("REAL_REVIEW_EVENT",json.dumps(review(chart,multi["segment_id"],multi["candidates"][1]["display_label"])),flush=True)
    # Research-only alternative. No production dependency or automatic choice.
    try:
        import subprocess
        env={**os.environ,"OMP_NUM_THREADS":"2","MKL_NUM_THREADS":"2"}
        subprocess.run(["python","-m","demucs","-n","htdemucs","--two-stems","drums","--device","cpu","--float32","--shifts","0","-o",str(root/"demucs"),str(mixpath)],env=env,check=True,timeout=240)
        d=load(root/"demucs"/"htdemucs"/"mix"/"drums.wav")
        report("drums_htdemucs_research_only",d,refs["drums"])
        report("drums_50_50_ensemble",.5*(d+pred["drums"]),refs["drums"])
    except Exception as e:print("DEMUCS_COMPARISON_BLOCKED",repr(e),flush=True)
