"""Standalone playback export from reviewed/recognized note events, no image guessing."""
from collections import defaultdict
from pathlib import Path
import math
import mido

def write_midi(score, destination, allow_unknown=False):
    """Render the note-event contract to MIDI, preserving distinct voices/staves.
    Single tempo and meter only; score remains provisional. No audio synthesis here.
    """
    bpm=score.get("bpm")
    assumed=bpm is None
    bpm=100 if assumed else float(bpm)
    if not math.isfinite(bpm) or not 20<=bpm<=300: raise ValueError("Invalid tempo")
    midi=mido.MidiFile(type=1,ticks_per_beat=960)
    conductor=midi.add_track("Score")
    conductor.append(mido.MetaMessage("set_tempo",tempo=mido.bpm2tempo(bpm)))
    conductor.append(mido.MetaMessage("time_signature",numerator=score["numerator"],denominator=score["denominator"]))
    groups=defaultdict(list)
    for event in score["notes"]: groups[event["scorePartId"]].append(event)
    channels=[i for i in range(16) if i!=9]
    if len(groups)>len(channels): raise ValueError("Too many independent playback channels")
    for channel,(part,events) in zip(channels,groups.items()):
        programs={e.get("midiProgram") for e in events}
        if len(programs)!=1: raise ValueError("Instrument changes not supported")
        program=next(iter(programs))
        if program is None:
            if not allow_unknown: raise ValueError("Unknown instrument: choose playback instrument first")
            program=0
        track=midi.add_track(part)
        track.append(mido.Message("program_change",program=int(program),channel=channel))
        schedule=[]
        for e in events:
            start=round(float(e["startBeats"])*960)
            duration=max(1,round(float(e["lengthBeats"])*960))
            pitch=int(e["midi"])
            if start<0 or not 0<=pitch<=127: raise ValueError("Invalid note")
            schedule.append((start,1,pitch,int(e.get("velocity",90))))
            schedule.append((start+duration,0,pitch,0))
        cursor=0
        active=set()
        for tick,on,pitch,vel in sorted(schedule):
            if on and pitch in active: raise ValueError("Overlapping same-pitch events require review")
            if on: active.add(pitch)
            else: active.discard(pitch)
            track.append(mido.Message("note_on" if on else "note_off",channel=channel,note=pitch,velocity=vel,time=tick-cursor))
            cursor=tick
    midi.save(str(destination))
    return {"file":Path(destination).name,"tempo_bpm":bpm,"tempo_assumed":assumed,
            "note_count":len(score["notes"]),"needs_review":True}

if __name__=="__main__":
    import argparse,json
    from musicxml import parse_score,extract_xml
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("score",type=Path);parser.add_argument("output",type=Path)
    parser.add_argument("--allow-unknown",action="store_true")
    args=parser.parse_args()
    if args.output.exists(): raise ValueError("Output exists")
    score=parse_score(extract_xml(args.score.read_bytes(),args.score.name))
    print(json.dumps(write_midi(score,args.output,args.allow_unknown)))
