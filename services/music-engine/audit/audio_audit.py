"""Integration audit: no mock inference. Logs results independently of failures."""
import json, tempfile, time, subprocess, traceback
from pathlib import Path
import numpy as np
import soundfile as sf
from engine import process, analyze, transcribe, normalize, RATE
from chords import recognize
from notation import clock, combine
import librosa
import pretty_midi

results = {}
def test(name, fn):
    start = time.monotonic()
    try:
        result = fn()
        results[name] = {"status": "executed", "seconds": round(time.monotonic()-start,2), **result}
    except Exception as e:
        results[name] = {"status": "failed", "error": repr(e), "seconds": round(time.monotonic()-start,2)}
        traceback.print_exc()
    print("AUDIT", name, json.dumps(results[name], allow_nan=False), flush=True)

with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    def youtube():
        url = "https://www.youtube.com/watch?v=X3_VQHd6YN4"
        run = subprocess.run(["python", "engine.py", "normalize", url, str(root/"youtube")],
                             capture_output=True,text=True)
        return {"status": "unsupported" if run.returncode else "unexpected_success", "exit_code":run.returncode,
                "message":run.stderr.strip(), "url":url}
    test("youtube_url", youtube)
    def get_real(key):
        p = Path(librosa.example(key))
        y, sr = librosa.load(p, sr=RATE, mono=False, duration=20)
        target = root/(key+".wav")
        sf.write(target,y.T,sr,subtype="FLOAT")
        return target
    def real_analysis():
        p = get_real("nutcracker")
        out = root/"real-analysis"
        r = process(p,out,"analyze")
        c = json.loads((out/"chords.json").read_text())
        return {"source":"librosa nutcracker (first 20 s)", "analysis":r["analysis"],
                "chords":c["segments"][:20], "total_segments":len(c["segments"]),
                "accuracy":"not scored; no time-aligned references"}
    test("real_recording_analysis", real_analysis)
    def controlled():
        sr = 22050
        t = np.arange(sr * 8)/sr
        y = np.zeros_like(t)
        for i in range(16):
            start = i*sr//2
            n = sr//40
            y[start:start+n] = 0.7*np.exp(-np.linspace(0,8,n))*np.sin(2*np.pi*1000*np.arange(n)/sr)
        path=root/"beats.wav"; sf.write(path,y,sr)
        beat_result=analyze(path)
        # 2 seconds per chord, no ambiguous transition windows used for accuracy.
        expected=[("C",[60,64,67]),("Am",[57,60,64]),("F",[53,57,60]),("G7",[55,59,62,65])]
        x=np.zeros(sr*8)
        tt=np.arange(sr*2)/sr
        for i,(_, pitches) in enumerate(expected):
            x[i*sr*2:(i+1)*sr*2]=sum(0.1*np.sin(2*np.pi*440*2**((m-69)/12)*tt) for m in pitches)
        path=root/"progression.wav"; sf.write(path,x,sr)
        c=recognize(path,np.arange(.5,8,.5))
        labels=[]
        for i,(label,_) in enumerate(expected):
            interior=[s["label"] for s in c["segments"] if i*2+.49<=s["start_seconds"] and s["end_seconds"]<=(i+1)*2-.49]
            labels.append({"expected":label,"detected":interior,"matched":sum(v==label for v in interior)})
        return {"expected_bpm":120,"detected_bpm":beat_result["tempo_bpm"],"beat_count":len(beat_result["beats_seconds"]),
                "progression":labels}
    test("known_tempo_chord_progression",controlled)
    def voice():
        p=Path("/tmp/vocadito_10.wav")
        target=root/"voice.wav"; normalize(p,target)
        out=root/"voice-out";out.mkdir()
        r=transcribe(target,out,True,clock(100))
        ev=json.loads((out/r["notes"]).read_text())
        return {"source":"Vocadito 10 / Spotify Basic Pitch test sample (CC BY 4.0)", "note_count":len(ev),
                "midi":(out/r["midi"]).stat().st_size,"musicxml":(out/r["musicxml"]).stat().st_size if "musicxml" in r else None,
                "first_notes":ev[:5], "accuracy":"not scored against human annotation"}
    test("real_voice_transcription",voice)
    def piano():
        p=get_real("pistachio"); target=root/"piano-real.wav"; p.rename(target); p=target; out=root/"piano-out";out.mkdir()
        p2=root/"piano.wav"; p.rename(p2); r=transcribe(p2,out,True,clock(100));ev=json.loads((out/r["notes"]).read_text())
        return {"source":"Lena Orsa, Pistachio Ice Cream Ragtime / librosa (first 20 s)", "note_count":len(ev),"musicxml":r.get("musicxml"),
                "first_notes":ev[:5], "accuracy":"not scored against human annotation"}
    test("real_piano_transcription",piano)
    def violin():
        target=root/"violin.wav"; normalize(Path("/tmp/violin_a4.wav"),target)
        out=root/"violin-out";out.mkdir()
        r=transcribe(target,out,True,clock(100)); ev=json.loads((out/r["notes"]).read_text())
        pitches=[e["midi_pitch"] for e in ev]
        return {"source":"VSCO 2 CE Lily Lyons solo violin A4 vibrato, CC0", "expected_pitch":69,"pitches":pitches,"matched_a4":69 in pitches,"musicxml":r.get("musicxml")}
    test("real_violin_transcription",violin)
    def exact_notes():
        # Known synthetic pitch sequence, actual Basic Pitch inference.
        sr=RATE; y=np.zeros(sr*6)
        expected=[60,64,67,72,69,65]
        for i,m in enumerate(expected):
            t=np.arange(int(sr*.75))/sr
            freq=440*2**((m-69)/12)
            y[i*sr:i*sr+len(t)]=.18*(np.sin(2*np.pi*freq*t)+.3*np.sin(4*np.pi*freq*t))*np.minimum(t/.02,1)*np.minimum((.75-t)/.03,1)
        file=root/"piano.wav";sf.write(file,y,sr)
        out=root/"known-out";out.mkdir()
        r=transcribe(file,out,True,clock(60))
        events=json.loads((out/r["notes"]).read_text())
        hits=sum(any(e["midi_pitch"]==m and abs(e["start_seconds"]-i)<.15 for e in events) for i,m in enumerate(expected))
        return {"expected":expected,"actual":[e["midi_pitch"] for e in events],"matched_onsets_150ms":hits,"predicted_notes":len(events),"musicxml":r.get("musicxml")}
    test("known_note_transcription",exact_notes)
    def arrangement():
        # Real transcription results when available; no fabricated notes.
        out=root/"combined";out.mkdir()
        entries={}
        for name,src in (("voice",root/"voice-out"),("piano",root/"piano-out"),("violin",root/"violin-out")):
            if not (src/(name+".notes.json")).is_file() and name=="piano":
                src=root/"piano-out";stem="brahms"
            else: stem=name
            if not (src/(stem+".notes.json")).is_file(): continue
            import shutil
            for ext in (".mid",".notes.json"):
                shutil.copyfile(src/(stem+ext),out/(name+ext))
            entries[name]={"notes":name+".notes.json","midi":name+".mid"}
        if len(entries)<3: raise RuntimeError("Three real transcription outputs required")
        result=combine(out,entries,clock(100),True)
        midi=pretty_midi.PrettyMIDI(str(out/result["midi"]))
        return {"parts":[{"name":i.name,"program":int(i.program),"notes":len(i.notes)} for i in midi.instruments],
                "score":result.get("musicxml"),"warning":"three independent recordings; not a synchronized separated song"}
    test("combined_real_transcriptions",arrangement)
print("AUDIO_AUDIT_RESULT",json.dumps(results,allow_nan=False),flush=True)
