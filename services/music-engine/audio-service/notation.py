"""Common-clock MIDI and MusicXML export, using existing transcription notes."""
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

PROGRAMS = {"piano": 0, "violin": 40, "voice": 53, "mix": 0, "bass": 33, "saxophone": 65, "keys": 4, "digital-piano": 0, "trumpet": 56, "clarinet": 71, "bassoon": 70}


def clock(tempo=None, meter="4/4"):
    if tempo is not None and (not math.isfinite(float(tempo)) or not 20 <= float(tempo) <= 300):
        raise ValueError("Tempo must be between 20 and 300 BPM")
    n, d = (int(x) for x in meter.split("/"))
    if not 1 <= n <= 16 or d not in (2, 4, 8, 16):
        raise ValueError("Unsupported time signature")
    return {"bpm": float(tempo) if tempo is not None else 120.0,
            "tempo_assumed": tempo is None, "meter": meter,
            "meter_assumed": True, "origin_seconds": 0.0,
            "needs_review": True}


def retime_midi(midi, name, reference):
    import pretty_midi
    out = pretty_midi.PrettyMIDI(initial_tempo=reference["bpm"], resolution=960)
    n, d = map(int, reference["meter"].split("/"))
    out.time_signature_changes.append(pretty_midi.TimeSignature(n, d, 0))
    for source in midi.instruments:
        instrument = pretty_midi.Instrument(PROGRAMS.get(name, 0), name=name.title())
        instrument.notes = list(source.notes)
        instrument.pitch_bends = list(source.pitch_bends)
        instrument.control_changes = list(source.control_changes)
        out.instruments.append(instrument)
    return out


def write_score(midi_path, xml_path, names):
    from music21 import converter
    score = converter.parse(str(midi_path), quantizePost=True,
                            quarterLengthDivisors=(4, 3))
    parts = list(score.parts)
    if len(parts) != len(names):
        raise ValueError(f"Expected {len(names)} score parts, found {len(parts)}")
    for part, name in zip(parts, names):
        part.partName = name.title()
    score.write("musicxml", fp=str(xml_path))
    # music21 adds a standard external DTD; remove it from this locally
    # generated artifact so JenLow's existing strict MusicXML importer can
    # accept the score-partwise file without fetching external declarations.
    root = ET.parse(xml_path).getroot()
    if root.tag != "score-partwise":
        raise ValueError("Expected score-partwise MusicXML")
    ET.ElementTree(root).write(xml_path, encoding="utf-8", xml_declaration=True)


def combine(out, transcriptions, reference, notation=True):
    import pretty_midi
    out = Path(out)
    combined = pretty_midi.PrettyMIDI(initial_tempo=reference["bpm"], resolution=960)
    n, d = map(int, reference["meter"].split("/"))
    combined.time_signature_changes.append(pretty_midi.TimeSignature(n, d, 0))
    tracks = []
    for name, info in transcriptions.items():
        events = json.loads((out / info["notes"]).read_text(encoding="utf-8"))
        midi = pretty_midi.PrettyMIDI(str(out / info["midi"]))
        if events:
            if len(midi.instruments) != 1:
                raise ValueError(f"Expected one nonempty MIDI instrument for {name}")
            combined.instruments.extend(midi.instruments)
        tracks.append({"instrument": name, "notes": events})
    timeline = out / "arrangement.notes.json"
    timeline.write_text(json.dumps({"clock": reference, "tracks": tracks,
                                    "needs_review": True}, indent=2, allow_nan=False),
                        encoding="utf-8")
    result = {"notes": timeline.name, "clock": reference, "needs_review": True}
    if not combined.instruments:
        result["warning"] = "No notes detected in any stem"
        return result
    midi_path = out / "arrangement.mid"
    combined.write(str(midi_path))
    result["midi"] = midi_path.name
    if notation:
        xml = out / "arrangement.musicxml"
        write_score(midi_path, xml, [i.name for i in combined.instruments])
        result["musicxml"] = xml.name
    return result
