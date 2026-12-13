import json,tempfile,time
from pathlib import Path
from engine import transcribe,process
from notation import clock
from chords import classify
import numpy as np
from links import reference,download
root=Path("/tmp/jenlow-samples")
with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp)
    for name,pitch in [("violin",69),("saxophone",69),("bass",40)]:
        path=root/(name+".wav")
        for method in ["poly","mono"]:
            dest=out/(name+"-"+method);dest.mkdir()
            try:
                t=time.monotonic()
                result=transcribe(path,dest,True,clock(100),name,method)
                events=json.loads((dest/result["notes"]).read_text())
                total=sum(e["end_seconds"]-e["start_seconds"] for e in events)
                hit=sum(e["end_seconds"]-e["start_seconds"] for e in events if e["midi_pitch"]==pitch)
                print("SOLO_AUDIT",json.dumps({"instrument":name,"method":method,"expected_midi":pitch,"pitches":[e["midi_pitch"] for e in events],"correct_pitch_duration_fraction":hit/total if total else 0,"seconds":time.monotonic()-t, "musicxml":result.get("musicxml")}),flush=True)
            except Exception as e:print("SOLO_AUDIT",json.dumps({"instrument":name,"method":method,"error":repr(e)}),flush=True)
    x=np.zeros(12);x[[0,4,7,9]]=1
    print("CHORD_CONTEXT_AUDIT",json.dumps({"without_bass":classify(x,.1),"C_bass":classify(x,.1,np.eye(12)[0]),"A_bass":classify(x,.1,np.eye(12)[9])}),flush=True)
    for url in ["https://www.youtube.com/watch?v=nr7238qgtJM","https://music.youtube.com/watch?v=nr7238qgtJM","https://open.spotify.com/track/0123456789012345678901","https://www.deezer.com/track/12345"]:
        print("LINK_AUDIT",json.dumps(reference(url)),flush=True)
    import subprocess
    url="https://raw.githubusercontent.com/nbrosowsky/tonejs-instruments/622c2f1c32c8cfce4158ddc3eb26e518ddef37e5/samples/bass-electric/E2.wav"
    cmd=[__import__("sys").executable,"engine.py","normalize",url,str(out/"remote"),"--authorized-media","--allow-media-host","raw.githubusercontent.com"]
    run=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    print("DIRECT_MEDIA_AUDIT",json.dumps({"exit":run.returncode,"result":run.stdout,"error":run.stderr}),flush=True)
