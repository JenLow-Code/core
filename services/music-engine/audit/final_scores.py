"""Three original calibration scores with independently specified events."""
import io,json,sys,collections,subprocess,shutil,base64
from pathlib import Path
from PIL import Image,ImageOps,ImageFilter
import verovio,cairosvg,mido,soundfile as sf
from app import analyze_score, analyze_document
from musicxml import parse_score
from score_playback import write_midi
kind=sys.argv[1]
# Distinct scores: piano 4/4 two staves, violin 3/4 varied rhythm, bass 4/4.
spec={
"piano":("Piano",4,1,[[(67,1),(69,1),(71,1),(72,1)],[(74,1),(76,1),(78,1),(79,1)],[(79,1),(77,1),(76,1),(74,1)],[(72,1),(71,1),(69,1),(67,1)]],[43,50,48,43]),
"violin":("Violin",3,0,[[(69,1),(72,2)],[(74,1),(76,1),(77,1)],[(76,2),(74,1)],[(72,1),(71,1),(69,1)]],[]),
"bass":("Electric Bass",4,0,[[(40,2),(43,1),(45,1)],[(48,1),(47,1),(43,2)],[(41,1),(45,1),(48,1),(50,1)],[(43,2),(40,2)]],[])
}
name,meter,key,bars,bass=spec[kind]
pitch=[("C",0),("C",1),("D",0),("E",-1),("E",0),("F",0),("F",1),("G",0),("A",-1),("A",0),("B",-1),("B",0)]
wanted=collections.Counter()
def note(p,d,staff=1):
    s,a=pitch[p%12];o=p//12-1
    alt=f"<alter>{a}</alter>" if a else ""
    natural="<accidental>natural</accidental>" if s=="F" and a==0 and key==1 else ""
    return f"<note><pitch><step>{s}</step>{alt}<octave>{o}</octave></pitch><duration>{d}</duration><voice>{staff}</voice><type>{ {1:'quarter',2:'half',4:'whole'}[d]}</type>{natural}<staff>{staff}</staff></note>"
xml=f'<score-partwise version="4.0"><work><work-title>JenLow {kind} calibration</work-title></work><part-list><score-part id="P1"><part-name>{name}</part-name></score-part></part-list><part id="P1">'
for i,bar in enumerate(bars):
    xml+=f'<measure number="{i+1}">'
    if not i:
        clefs='<staves>2</staves><clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef>' if bass else '<clef><sign>F</sign><line>4</line></clef>' if kind=="bass" else '<clef><sign>G</sign><line>2</line></clef>'
        xml+=f'<attributes><divisions>1</divisions><key><fifths>{key}</fifths></key><time><beats>{meter}</beats><beat-type>4</beat-type></time>{clefs}</attributes>'
    pos=i*meter
    for p,d in bar:xml+=note(p,d);wanted[(p,float(pos),float(d),1)]+=1;pos+=d
    if bass:xml+="<backup><duration>4</duration></backup>"+note(bass[i],4,2);wanted[(bass[i],float(i*4),4.,2)]+=1
    xml+="</measure>"
xml+="</part></score-partwise>"
def keys(r):return collections.Counter((x["midi"],x["startBeats"],x["lengthBeats"],x["scoreStaff"]) for x in r["notes"])
def log(**d):print("FINAL_SCORE",json.dumps({"score":kind,**d}),flush=True)
r=parse_score(xml.encode());assert keys(r)==wanted
root=Path("/tmp/final-score")/kind;root.mkdir(parents=True,exist_ok=True)
(root/"reference.musicxml").write_text(xml)
tk=verovio.toolkit();tk.setOptions({"pageWidth":2100,"pageHeight":1400,"scale":55,"adjustPageHeight":True,"breaks":"none"})
assert tk.loadData(xml)
image=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=tk.renderToSVG(1).encode(),output_width=2400,background_color="white"))).convert("RGB")
image.save(root/"reference.png")
# normal and upside down are distinct from time-reversal of music.
failures=[]
for variant in ["normal","upside_down","upside_down_corrected","pdf"]:
    buf=io.BytesIO()
    im=image.rotate(180) if variant.startswith("upside_down") else image
    if variant=="pdf":im.save(buf,format="PDF",resolution=300)
    else:im.save(buf,format="PNG")
    try:
        found=analyze_document("data:application/pdf;base64,"+base64.b64encode(buf.getvalue()).decode()) if variant=="pdf" else analyze_score(buf.getvalue(),rotation=180 if variant=="upside_down_corrected" else 0)
        actual=keys(found);matched=sum((actual&wanted).values())
        log(stage="omr",variant=variant,status="executed",reference=sum(wanted.values()),predicted=sum(actual.values()),exact=matched,measures=found["measureCount"])
        if variant!="upside_down" and actual!=wanted:failures.append(variant+" exact note mismatch")
        (root/(variant+".musicxml")).write_text(found["musicXml"])
        mid=root/(variant+".mid");info=write_midi(found,mid,allow_unknown=True)
        ons=sum(m.type=="note_on" and m.velocity>0 for t in mido.MidiFile(mid).tracks for m in t)
        wav=root/(variant+".wav")
        if shutil.which("fluidsynth") and Path("/usr/share/sounds/sf2/FluidR3_GM.sf2").is_file():
            subprocess.run(["fluidsynth","-ni","/usr/share/sounds/sf2/FluidR3_GM.sf2",str(mid),"-F",str(wav),"-r","44100"],check=True,timeout=60,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            renderer="fluidsynth"
        else:
            # Test-only oscillator renders actual recognized MIDI; not a product synth.
            import numpy as np
            song=mido.MidiFile(mid);rate=44100;t=0;active={};events=[]
            for msg in song:
                t+=msg.time
                if msg.type=="note_on" and msg.velocity:active[(msg.channel,msg.note)]=(t,msg.velocity)
                elif msg.type=="note_off" or (msg.type=="note_on" and not msg.velocity):
                    onset=active.pop((msg.channel,msg.note),None)
                    if onset:events.append((onset[0],t,msg.note,onset[1]))
            data=np.zeros(max(1,int((t+.1)*rate)),dtype=np.float32)
            for a,b,n,v in events:
                lo=int(a*rate);hi=min(len(data),int(b*rate));tt=np.arange(max(0,hi-lo))/rate
                env=np.minimum(1,tt/.015)*np.minimum(1,np.maximum(0,(b-a-tt)/.025))
                data[lo:hi]+=.08*(v/127)*np.sin(2*np.pi*440*2**((n-69)/12)*tt)*env
            sf.write(wav,data,rate,subtype="FLOAT");renderer="test_only_midi_oscillator"
        log(stage="playback",variant=variant,status="executed",note_ons=ons,frames=sf.info(wav).frames,renderer=renderer)
        if variant!="upside_down" and (ons!=sum(wanted.values()) or sf.info(wav).frames<=0):failures.append(variant+" playback mismatch")
    except Exception as e:
        log(stage="omr_or_playback",variant=variant,status="failed",error=str(getattr(e,"detail",repr(e))))
        if variant!="upside_down":failures.append(variant+" "+str(getattr(e,"detail",repr(e))))
if failures:raise AssertionError("; ".join(failures))
