"""Known notes -> rendered sheet -> OMR -> exact note and timing comparison."""
import io,json,time,collections
from pathlib import Path
import tempfile
from PIL import Image,ImageOps,ImageFilter,ImageEnhance
import verovio,cairosvg
from app import analyze_score
from musicxml import parse_score
from score_playback import write_midi
import mido, subprocess, wave, os
# Original calibration exercise, no copyrighted song.
# Four bars, quarter notes, explicit absolute pitches in a G-major key.
notes=[("G",0,4),("A",0,4),("B",0,4),("C",0,5),
       ("D",0,5),("E",0,5),("F",1,5),("G",0,5),
       ("G",0,5),("F",0,5),("E",0,5),("D",0,5),
       ("C",0,5),("B",0,4),("A",0,4),("G",0,4)]
bass=[("G",0,2),("D",0,3),("C",0,3),("G",0,2)]
def note(p,d=1,staff=1):
    step,alter,octave=p
    accidental=f"<alter>{alter}</alter>" if alter else ""
    natural="<accidental>natural</accidental>" if step=="F" and alter==0 else ""
    return f"<note><pitch><step>{step}</step>{accidental}<octave>{octave}</octave></pitch><duration>{d}</duration><voice>{staff}</voice><type>{'whole' if d==4 else 'quarter'}</type>{natural}<staff>{staff}</staff></note>"
xml='<score-partwise version="4.0"><work><work-title>JenLow calibration</work-title></work><part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list><part id="P1">'
for i in range(4):
    xml+=f'<measure number="{i+1}">'
    if not i: xml+='<attributes><divisions>1</divisions><key><fifths>1</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves><clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>'
    xml+="".join(note(p) for p in notes[i*4:i*4+4])+"<backup><duration>4</duration></backup>"+note(bass[i],4,2)+"</measure>"
xml+="</part></score-partwise>"
expected=parse_score(xml.encode())
assert len(expected["notes"])==20 and {n["midi"] for n in expected["notes"]}.issuperset({77,78})
# Independent fixed expected tuples, not just self-consistency of the same parser.
wanted=collections.Counter()
pitchclass={"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}
for i,(s,a,o) in enumerate(notes): wanted[(12*(o+1)+pitchclass[s]+a,float(i),1.0,1)]+=1
for i,(s,a,o) in enumerate(bass): wanted[(12*(o+1)+pitchclass[s]+a,float(i*4),4.0,2)]+=1
def event_keys(result):
    return collections.Counter((n["midi"],n["startBeats"],n["lengthBeats"],n["scoreStaff"]) for n in result["notes"])
assert event_keys(expected)==wanted
tk=verovio.toolkit()
tk.setOptions({"pageWidth":2100,"pageHeight":1400,"scale":55,"adjustPageHeight":True,"breaks":"none"})
if not tk.loadData(xml): raise RuntimeError("Verovio did not render source MusicXML")
svg=tk.renderToSVG(1)
png=cairosvg.svg2png(bytestring=svg.encode(),output_width=2400,background_color="white")
image=Image.open(io.BytesIO(png)).convert("RGB")
artifacts=Path("/tmp/jenlow-roundtrip");artifacts.mkdir(exist_ok=True)
(artifacts/"reference.musicxml").write_text(xml)
image.save(artifacts/"reference.png")
print("GROUND_TRUTH",json.dumps({"reference_notes":len(expected["notes"]),"image_size":image.size,"measure_count":4}),flush=True)
for variant in ["clean","rotated_blurred"]:
    buf=io.BytesIO()
    im=image if variant=="clean" else ImageEnhance.Contrast(ImageOps.grayscale(image).rotate(3,expand=True,fillcolor=230)).enhance(.7).filter(ImageFilter.GaussianBlur(.6))
    im.save(buf,format="PNG")
    t=time.monotonic()
    try:
        # Use the actual image entrypoint, no bypass and no mocked recognition.
        found=analyze_score(buf.getvalue())
        actual=event_keys(found);match=sum((wanted&actual).values())
        if variant=="clean":
            (artifacts/"recognized.musicxml").write_text(found["musicXml"])
            (artifacts/"recognized.notes.json").write_text(json.dumps(found["notes"],indent=2))
            mid=artifacts/"recognized.mid"; info=write_midi(found,mid)
            count=sum(m.type=="note_on" and m.velocity>0 for track in mido.MidiFile(mid).tracks for m in track)
            print("SCORE_PLAYBACK_MIDI",json.dumps({**info,"midi_note_ons":count}),flush=True)
            sf=Path("/usr/share/sounds/sf2/FluidR3_GM.sf2")
            if sf.is_file():
                wav=artifacts/"recognized.wav"
                subprocess.run(["fluidsynth","-ni",str(sf),str(mid),"-F",str(wav),"-r","44100"],check=True,timeout=60)
                with wave.open(str(wav)) as f: print("SCORE_PLAYBACK_WAV",json.dumps({"frames":f.getnframes(),"sample_rate":f.getframerate(),"seconds":f.getnframes()/f.getframerate()}),flush=True)
        print("OMR_ROUNDTRIP",json.dumps({"variant":variant,"expected":20,"predicted":sum(actual.values()),"exact_pitch_start_duration_staff":match,"precision":match/max(sum(actual.values()),1),"recall":match/20,"missing":[list(k) for k in (wanted-actual).elements()],"extra":[list(k) for k in (actual-wanted).elements()],"measures":found["measureCount"],"seconds":time.monotonic()-t}),flush=True)
    except Exception as e: print("OMR_ROUNDTRIP",json.dumps({"variant":variant,"error":str(getattr(e,"detail",repr(e)))}),flush=True)
