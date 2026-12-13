import json
import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from chords import boundaries, classify, recognize
from notation import clock, combine, retime_midi, write_score


class ChordsTests(unittest.TestCase):
    def test_triads_and_seventh(self):
        for tones, name in [([0,4,7], "C"), ([9,0,4], "Am"), ([7,11,2,5], "G7")]:
            x = np.zeros(12)
            x[tones] = 1
            self.assertEqual(classify(x, 0.1)["label"], name)

    def test_silence_and_single_note_not_chord(self):
        self.assertEqual(classify(np.ones(12), 0)["label"], "N")
        self.assertEqual(classify(np.eye(12)[0], 0.1)["label"], "N")

    def test_grid_covers_recording(self):
        edges, method = boundaries(3.2, [0.5, 1, 2])
        self.assertEqual(edges[0], 0)
        self.assertEqual(edges[-1], 3.2)
        self.assertTrue(all(b > a for a,b in zip(edges, edges[1:])))
        self.assertEqual(method, "beat_with_gap_fallback")

    def test_real_audio_chord_fixture(self):
        import soundfile as sf
        sr = 22050
        t = np.arange(sr * 3) / sr
        y = sum(0.1 * np.sin(2 * np.pi * f * t) for f in (261.6256, 329.6276, 391.9954))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "chord.wav"
            sf.write(p, y, sr)
            result = recognize(p, [0.5, 1.0, 1.5, 2.0, 2.5])
            self.assertEqual(result["segments"][2]["label"], "C")
            self.assertEqual(result["segments"][-1]["end_seconds"], 3.0)


class NotationTests(unittest.TestCase):
    def test_combined_midi_and_musicxml_preserve_parts(self):
        import pretty_midi
        ref = clock(100)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            parts = {}
            for name, pitch in [("violin", 72), ("piano", 60), ("voice", 67)]:
                original = pretty_midi.PrettyMIDI()
                inst = pretty_midi.Instrument(0)
                inst.notes.append(pretty_midi.Note(90, pitch, 0.6, 1.2))
                original.instruments.append(inst)
                m = retime_midi(original, name, ref)
                m.write(str(out / (name + ".mid")))
                events = [{"start_seconds": 0.6, "end_seconds": 1.2, "midi_pitch": pitch}]
                (out / (name + ".notes.json")).write_text(json.dumps(events))
                parts[name] = {"midi": name + ".mid", "notes": name + ".notes.json"}
            result = combine(out, parts, ref)
            midi = pretty_midi.PrettyMIDI(str(out / result["midi"]))
            self.assertEqual([i.program for i in midi.instruments], [40, 0, 53])
            for i in midi.instruments:
                self.assertAlmostEqual(i.notes[0].start, 0.6, places=3)
                self.assertAlmostEqual(i.notes[0].end, 1.2, places=3)
            xml = out / result["musicxml"]
            root = ET.parse(xml).getroot()
            self.assertEqual(len(root.findall("part")), 3)
            self.assertNotIn("<!DOCTYPE", xml.read_text())
            self.assertEqual([e.text for e in root.findall("part-list/score-part/part-name")],
                             ["Violin", "Piano", "Voice"])

    def test_clock_marks_assumptions(self):
        self.assertTrue(clock()["tempo_assumed"])
        self.assertTrue(clock(100)["meter_assumed"])
        self.assertEqual(clock(100)["bpm"], 100)


class BassContextTests(unittest.TestCase):
    def test_identical_chroma_different_bass(self):
        x=np.zeros(12);x[[0,4,7,9]]=1
        self.assertEqual(classify(x,.1,np.eye(12)[0])["label"],"C6")
        self.assertEqual(classify(x,.1,np.eye(12)[9])["label"],"Am7")


class ChordReviewTests(unittest.TestCase):
    def test_bass_ranks_but_does_not_resolve_equivalent_chords(self):
        x=np.zeros(12);x[[0,4,7,9]]=1
        for bass,label,other in [(0,"C6","Am7/C"),(9,"Am7","C6/A")]:
            result=classify(x,.1,np.eye(12)[bass])
            self.assertEqual(result["label"],label)
            self.assertTrue(result["ambiguous"])
            self.assertIsNone(result["selected_label"])
            self.assertIn(other,[c["display_label"] for c in result["candidates"]])
    def test_silence_has_no_candidates(self):
        self.assertEqual(classify(np.zeros(12),0)["candidates"],[])


class ExtendedChordTests(unittest.TestCase):
    def test_jazz_ninth_available(self):
        x=np.zeros(12);x[[0,2,4,7,11]]=1
        result=classify(x,.1,np.eye(12)[0])
        self.assertEqual(result["label"],"Cmaj9")
        self.assertIn("Cmaj9",[c["label"] for c in result["candidates"]])
