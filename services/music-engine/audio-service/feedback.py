"""Local chord-review event contract. No automatic training or shared data upload."""
import argparse
import hashlib
import json
import re
from pathlib import Path

def review(chart, segment_id, choice, custom=None, allow_learning=False):
    segment = next((s for s in chart["segments"] if s.get("segment_id")==segment_id),None)
    if segment is None: raise ValueError("Unknown segment")
    offered = [c["display_label"] for c in segment.get("candidates",[])]
    if choice=="custom":
        if not isinstance(custom,str) or not re.fullmatch(r"[A-G][#b]?[A-Za-z0-9#b()+/ -]{0,40}",custom):
            raise ValueError("Provide a short chord symbol")
        selected=custom
    elif choice=="unresolved":
        selected=None
    elif choice in offered:
        selected=choice
    else: raise ValueError("Choose an offered chord, custom, or unresolved")
    # Keep selection separate from algorithm output; never overwrite prediction.
    return {"schema_version":1,"chart_sha256":hashlib.sha256(json.dumps(chart,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
            "segment_id":segment_id,"start_seconds":segment["start_seconds"],"end_seconds":segment["end_seconds"],
            "method":chart["method"],"harmonic_source":chart.get("harmonic_source","mix"),
            "candidates":segment.get("candidates",[]),"bass_note":segment.get("bass_note"),
            "selected_label":selected,"decision":"unresolved" if choice=="unresolved" else "custom" if choice=="custom" else "candidate",
            "learning_opt_in":bool(allow_learning and selected is not None),
            "annotation_kind":"musician_interpretation","contains_audio":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chart",type=Path);parser.add_argument("segment")
    parser.add_argument("choice");parser.add_argument("output",type=Path)
    parser.add_argument("--custom");parser.add_argument("--allow-learning",action="store_true")
    args=parser.parse_args()
    event=review(json.loads(args.chart.read_text(encoding="utf-8")),args.segment,args.choice,args.custom,args.allow_learning)
    with args.output.open("x",encoding="utf-8") as file:json.dump(event,file,indent=2,allow_nan=False)
    print(json.dumps(event,indent=2))
if __name__=="__main__":main()
