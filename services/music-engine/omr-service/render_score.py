"""Standalone, non-generative MusicXML -> MIDI -> SoundFont audio renderer."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import mido
from defusedxml import ElementTree as ET

PPQ = 960
MAX_BYTES = 4_000_000
MAX_NOTES = 20_000
MAX_SECONDS = 600
STEPS = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
PROGRAMS = {"piano": 0, "grand piano": 0, "acoustic grand piano": 0,
            "violin": 40, "viola": 41, "cello": 42, "violoncello": 42,
            "contrabass": 43, "flute": 73, "clarinet": 71, "trumpet": 56,
            "trombone": 57, "oboe": 68, "bassoon": 70, "harp": 46,
            "acoustic guitar": 24, "guitar": 24, "organ": 19}


class ScoreError(ValueError):
    pass


def number(text, what):
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError, TypeError) as exc:
        raise ScoreError("Invalid " + what) from exc


def ticks(value):
    return round(value * PPQ)


def parse(xml: bytes, default_bpm=None):
    if not xml or len(xml) > MAX_BYTES:
        raise ScoreError("MusicXML size exceeds limit")
    root = ET.fromstring(xml, forbid_dtd=False, forbid_entities=True, forbid_external=True)
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    if root.tag != "score-partwise":
        raise ScoreError("Expected score-partwise MusicXML")
    definitions = root.findall("./part-list/score-part")
    parts = root.findall("part")
    if not 1 <= len(parts) <= 15:
        raise ScoreError("Expected 1–15 pitched instrument parts")
    by_id = {}
    warnings = set()
    for definition in definitions:
        pid = definition.attrib["id"]
        label = (definition.findtext("part-name") or "").strip()
        programs = {int(x.text) - 1 for x in definition.findall("./midi-instrument/midi-program")}
        if len(programs) > 1:
            raise ScoreError("Multiple MIDI programs in part " + pid)
        if definition.find("./midi-instrument/midi-unpitched") is not None:
            raise ScoreError("Unpitched percussion not supported")
        program = next(iter(programs), PROGRAMS.get(label.lower()))
        if program is None or not 0 <= program <= 127:
            raise ScoreError("Unknown instrument: " + label + "; specify its MusicXML MIDI program")
        if pid in by_id:
            raise ScoreError("Duplicate part ID")
        by_id[pid] = (label, program)

    unsupported = {"repeat", "ending", "grace", "unpitched", "ornaments",
                   "glissando", "slide", "octave-shift", "transpose", "arpeggiate"}
    for e in root.iter():
        if e.tag in unsupported:
            raise ScoreError("Unsupported notation requires explicit correction: " + e.tag)
        if e.tag == "sound" and any(k in e.attrib for k in ("dacapo", "dalsegno", "tocoda", "fine")):
            raise ScoreError("Navigation marks must be expanded before rendering")
        if e.tag in {"dynamics", "articulations", "wedge", "pedal", "fermata"}:
            warnings.add("Expression/articulation not interpreted; notes and written durations only")

    tempos = {}
    def add_tempo(position, bpm):
        if not 20 <= bpm <= 300 or position < 0:
            raise ScoreError("Tempo must be between 20 and 300 quarter notes/minute")
        if position in tempos and tempos[position] != bpm:
            raise ScoreError("Conflicting tempo indications")
        tempos[position] = bpm

    tracks = []
    count = 0
    score_end = Fraction(0)
    seen_parts = set()
    for part in parts:
        pid = part.attrib.get("id")
        if pid not in by_id or pid in seen_parts:
            raise ScoreError("Missing or repeated instrument definition")
        seen_parts.add(pid)
        label, program = by_id[pid]
        divisions = Fraction(1)
        metre = Fraction(4)
        absolute = Fraction(0)
        notes = []
        ties = {}
        for mi, measure in enumerate(part.findall("measure")):
            cursor = Fraction(0)
            last_start = None
            extent = Fraction(0)
            for item in measure:
                if item.tag == "attributes":
                    if item.find("divisions") is not None:
                        divisions = number(item.findtext("divisions"), "divisions")
                        if divisions <= 0:
                            raise ScoreError("Invalid divisions")
                    if item.find("time") is not None:
                        n = number(item.findtext("time/beats"), "beats")
                        d = number(item.findtext("time/beat-type"), "beat type")
                        if n <= 0 or d <= 0:
                            raise ScoreError("Invalid metre")
                        metre = n * 4 / d
                elif item.tag in {"backup", "forward"}:
                    length = number(item.findtext("duration"), "cursor duration") / divisions
                    if length <= 0:
                        raise ScoreError("Invalid cursor duration")
                    cursor += length if item.tag == "forward" else -length
                    if cursor < 0:
                        raise ScoreError("Cursor before measure")
                    extent = max(extent, cursor)
                    last_start = None
                elif item.tag == "direction":
                    offset = number(item.findtext("offset", "0"), "tempo offset") / divisions
                    sound = item.find("sound")
                    metro = item.find("direction-type/metronome")
                    if sound is not None and "tempo" in sound.attrib:
                        add_tempo(absolute + cursor + offset, number(sound.attrib["tempo"], "tempo"))
                    elif metro is not None and metro.find("per-minute") is not None:
                        unit = metro.findtext("beat-unit")
                        units = {"whole": 4, "half": 2, "quarter": 1, "eighth": Fraction(1,2), "16th": Fraction(1,4)}
                        if unit not in units:
                            raise ScoreError("Unsupported metronome unit")
                        dots = len(metro.findall("beat-unit-dot"))
                        add_tempo(absolute + cursor + offset, number(metro.findtext("per-minute"), "tempo") * units[unit] * (2-Fraction(1,2**dots)))
                elif item.tag == "note":
                    length = number(item.findtext("duration"), "note duration") / divisions
                    if length <= 0:
                        raise ScoreError("Non-positive note duration")
                    if item.find("chord") is not None:
                        if last_start is None:
                            raise ScoreError("Chord without preceding note")
                        start = last_start
                    else:
                        start = cursor
                        last_start = cursor
                        cursor += length
                    extent = max(extent, start + length)
                    if item.find("rest") is not None:
                        continue
                    pitch = item.find("pitch")
                    if pitch is None:
                        raise ScoreError("Missing pitch")
                    step = pitch.findtext("step")
                    if step not in STEPS:
                        raise ScoreError("Invalid pitch step")
                    octave = number(pitch.findtext("octave"), "octave")
                    alter = number(pitch.findtext("alter", "0"), "pitch alteration")
                    # MusicXML pitch/alter is absolute; absence means natural.
                    midi = 12 * (octave + 1) + STEPS[step] + alter
                    if midi.denominator != 1 or not 0 <= midi <= 127:
                        raise ScoreError("Microtonal or out-of-range pitch")
                    midi = int(midi)
                    onset = absolute + start
                    end = onset + length
                    voice = (item.findtext("staff", "1"), item.findtext("voice", "1"), midi)
                    marks = {t.attrib.get("type") for t in item.findall("tie")}
                    if "stop" in marks:
                        if voice not in ties or ties[voice][1] != onset:
                            raise ScoreError("Unmatched or discontinuous tie")
                        event = ties.pop(voice)
                        event[1] = end
                    else:
                        if voice in ties:
                            raise ScoreError("Unclosed tie")
                        event = [onset, end, midi]
                        notes.append(event)
                        count += 1
                        if count > MAX_NOTES:
                            raise ScoreError("Note count exceeds limit")
                    if "start" in marks:
                        ties[voice] = event
            # Explicitly implicit measures are pickups. Do not silently shorten other bars.
            absolute += extent if measure.attrib.get("implicit") == "yes" else max(metre, extent)
        if ties:
            raise ScoreError("Unclosed tie at end of part")
        tracks.append(dict(id=pid, name=label, program=program, notes=notes))
        score_end = max(score_end, absolute)
    if not count:
        raise ScoreError("No pitched notes found")
    if default_bpm is not None:
        bpm = number(str(default_bpm), "tempo override")
        if not 20 <= bpm <= 300:
            raise ScoreError("Tempo override outside 20–300")
        tempos = {Fraction(0): bpm}
        warnings.add("User tempo override replaces score tempo changes")
    elif Fraction(0) not in tempos:
        raise ScoreError("No initial tempo; provide --tempo explicitly")
    tempo_map = sorted(tempos.items())
    seconds = Fraction(0)
    for i, (start, bpm) in enumerate(tempo_map):
        end = tempo_map[i+1][0] if i+1 < len(tempo_map) else score_end
        if start > score_end or end > score_end:
            raise ScoreError("Tempo beyond score")
        seconds += (end-start)*60/bpm
    if seconds > MAX_SECONDS:
        raise ScoreError("Score exceeds ten-minute rendering limit")
    return tracks, tempo_map, score_end, sorted(warnings)


def make_midi(tracks, tempos, end, destination):
    midi = mido.MidiFile(type=1, ticks_per_beat=PPQ)
    conductor = midi.add_track("Tempo")
    previous = 0
    for beat, bpm in tempos:
        tick = ticks(beat)
        conductor.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(float(bpm)), time=tick-previous))
        previous = tick
    conductor.append(mido.MetaMessage("end_of_track", time=ticks(end)-previous))
    channels = [i for i in range(16) if i != 9]
    for part, channel in zip(tracks, channels):
        track = midi.add_track(part["name"])
        track.append(mido.Message("program_change", channel=channel, program=part["program"]))
        # Reject overlapping notes of identical pitch on the same instrument;
        # MIDI channels cannot represent independent note-offs for identical pitches.
        by_pitch = defaultdict(list)
        for start, stop, pitch in part["notes"]:
            by_pitch[pitch].append((ticks(start), ticks(stop)))
        events = []
        for pitch, spans in by_pitch.items():
            merged = []
            for start, stop in sorted(spans):
                if stop <= start:
                    raise ScoreError("Note below MIDI tick resolution")
                if merged and start < merged[-1][1]:
                    raise ScoreError("Overlapping identical pitch in one instrument; review voices")
                merged.append([start, stop])
            for start, stop in merged:
                events.extend([(start, 1, pitch), (stop, 0, pitch)])
        previous = 0
        for tick, on, pitch in sorted(events):
            track.append(mido.Message("note_on" if on else "note_off", channel=channel,
                         note=pitch, velocity=80 if on else 0, time=tick-previous))
            previous = tick
        track.append(mido.MetaMessage("end_of_track", time=ticks(end)-previous))
    midi.save(str(destination))


def render(xml, destination, soundfont=None, tempo=None, stems=False, source="musicxml"):
    tracks, tempos, end, warnings = parse(xml, tempo)
    destination = Path(destination).resolve()
    if destination.exists():
        raise ScoreError("Output directory already exists")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if soundfont:
        soundfont = Path(soundfont).resolve(strict=True)
        for binary in ("fluidsynth", "ffmpeg"):
            if not shutil.which(binary):
                raise ScoreError("Missing executable: " + binary)
    with tempfile.TemporaryDirectory(prefix=".jenlow-render-", dir=destination.parent) as temp:
        staging = Path(temp) / "output"
        staging.mkdir()
        (staging / "score.musicxml").write_bytes(xml)
        make_midi(tracks, tempos, end, staging / "score.mid")
        def audio(stem):
            wav = staging / (stem + ".wav")
            subprocess.run(["fluidsynth", "-ni", "-F", str(wav), "-r", "44100",
                            "-g", "0.5", str(soundfont), str(staging / (stem + ".mid"))],
                           check=True, timeout=180, capture_output=True)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(wav),
                            "-codec:a", "libmp3lame", "-q:a", "2", str(staging / (stem + ".mp3"))],
                           check=True, timeout=180, capture_output=True)
            if not wav.stat().st_size or not (staging / (stem + ".mp3")).stat().st_size:
                raise ScoreError("Empty audio output")
        if soundfont:
            audio("score")
        if stems:
            for i, track in enumerate(tracks, 1):
                name = "part-%02d" % i
                make_midi([track], tempos, end, staging / (name + ".mid"))
                if soundfont:
                    audio(name)
        manifest = {"status": "needs_review" if source != "musicxml" or warnings else "rendered",
                    "source": source, "warnings": warnings + (["Compare OMR with original score"] if source != "musicxml" else []),
                    "tempo": [{"beat": float(b), "bpm": float(t)} for b,t in tempos],
                    "parts": [{"id": t["id"], "name": t["name"], "program": t["program"],
                               "noteCount": len(t["notes"])} for t in tracks],
                    "audio": bool(soundfont), "stems": stems}
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        staging.rename(destination)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--soundfont", type=Path, help="Omit for MIDI-only output")
    parser.add_argument("--tempo", type=float, help="Explicit constant quarter-note BPM")
    parser.add_argument("--stems", action="store_true")
    args = parser.parse_args()
    if args.input.stat().st_size > 16_000_000:
        parser.error("Input too large")
    data = args.input.read_bytes()
    suffix = args.input.suffix.lower()
    try:
        source = "musicxml"
        if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
            from app import _run_audiveris, preprocess, MAX_IMAGE_BYTES
            if len(data) > MAX_IMAGE_BYTES:
                raise ScoreError("Image too large")
            data = _run_audiveris(preprocess(data))
            source = "audiveris"
        elif suffix == ".pdf":
            from app import _run_audiveris
            if not data.startswith(b"%PDF-"):
                raise ScoreError("Invalid PDF signature")
            data = _run_audiveris(data, "original.pdf")
            source = "audiveris"
        elif suffix == ".mxl":
            from musicxml import extract_xml
            data = extract_xml(data, args.input.name)
        elif suffix not in {".xml", ".musicxml"}:
            raise ScoreError("Unsupported input type")
        print(json.dumps(render(data, args.output, args.soundfont, args.tempo, args.stems, source), indent=2))
    except (ScoreError, OSError, subprocess.SubprocessError) as exc:
        parser.exit(1, "Rendering failed: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
