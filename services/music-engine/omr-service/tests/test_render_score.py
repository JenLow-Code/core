from pathlib import Path
import json
import os
import shutil
import wave

import mido
import pytest
from defusedxml.common import DefusedXmlException

from render_score import parse, render, ScoreError

# Original two-part test score, not a transcription of a published work.
SCORE = b"""<score-partwise version="4.0">
<part-list>
<score-part id="V"><part-name>Violin</part-name><midi-instrument id="V1"><midi-program>41</midi-program></midi-instrument></score-part>
<score-part id="P"><part-name>Piano</part-name><midi-instrument id="P1"><midi-program>1</midi-program></midi-instrument></score-part>
</part-list>
<part id="V"><measure number="1"><attributes><divisions>2</divisions><key><fifths>1</fifths></key><time><beats>4</beats><beat-type>4</beat-type></time></attributes>
<direction><direction-type><metronome><beat-unit>quarter</beat-unit><per-minute>60</per-minute></metronome></direction-type><sound tempo="60"/></direction>
<note><rest/><duration>2</duration></note>
<note><pitch><step>F</step><octave>4</octave></pitch><duration>2</duration></note>
<note><pitch><step>G</step><octave>4</octave></pitch><duration>4</duration><tie type="start"/></note></measure>
<measure number="2"><direction><sound tempo="120"/></direction>
<note><pitch><step>G</step><octave>4</octave></pitch><duration>4</duration><tie type="stop"/></note>
<note><rest/><duration>4</duration></note></measure></part>
<part id="P"><measure number="1"><attributes><divisions>2</divisions><time><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves></attributes>
<note><pitch><step>C</step><octave>4</octave></pitch><duration>8</duration><voice>1</voice><staff>1</staff></note>
<note><chord/><pitch><step>E</step><octave>4</octave></pitch><duration>8</duration><voice>1</voice><staff>1</staff></note>
<backup><duration>8</duration></backup>
<note><pitch><step>C</step><octave>3</octave></pitch><duration>8</duration><voice>2</voice><staff>2</staff></note></measure>
<measure number="2"><note><rest measure="yes"/><duration>8</duration></note></measure></part></score-partwise>"""


def test_events_and_instrument_identity():
    tracks, tempos, end, warnings = parse(SCORE)
    assert [t["program"] for t in tracks] == [40, 0]
    assert tracks[0]["notes"] == [[1, 2, 65], [2, 6, 67]]
    assert sorted(tracks[1]["notes"]) == [[0, 4, 48], [0, 4, 60], [0, 4, 64]]
    assert tempos == [(0, 60), (4, 120)]
    assert end == 8
    assert not warnings


def test_midi_and_stems(tmp_path):
    out = tmp_path / "output"
    render(SCORE, out, stems=True)
    mid = mido.MidiFile(out / "score.mid")
    assert len(mid.tracks) == 3
    assert mid.length == pytest.approx(6)
    assert [next(m.program for m in t if m.type == "program_change") for t in mid.tracks[1:]] == [40, 0]
    assert len(mido.MidiFile(out / "part-01.mid").tracks) == 2
    assert len(mido.MidiFile(out / "part-02.mid").tracks) == 2
    assert json.loads((out / "manifest.json").read_text())["parts"][0]["noteCount"] == 2
    assert (out / "score.musicxml").read_bytes() == SCORE


def test_review_and_explicit_tempo(tmp_path):
    info = render(SCORE, tmp_path / "review", tempo=60, source="audiveris")
    assert info["status"] == "needs_review"
    assert mido.MidiFile(tmp_path / "review" / "score.mid").length == pytest.approx(8)
    assert any("Compare OMR" in w for w in info["warnings"])


def test_refuse_unsupported_and_unknown(tmp_path):
    with pytest.raises(ScoreError, match="Unsupported notation"):
        render(SCORE.replace(b"</measure>", b'<barline><repeat direction="backward"/></barline></measure>', 1), tmp_path / "repeat")
    assert not (tmp_path / "repeat").exists()
    with pytest.raises(ScoreError, match="Unknown instrument"):
        parse(SCORE.replace(b"Violin", b"Mystery").replace(b"<midi-program>41</midi-program>", b""))
    with pytest.raises(DefusedXmlException):
        parse(b'<!DOCTYPE score-partwise [<!ENTITY x "bad">]><score-partwise>&x;</score-partwise>')


def test_no_overwrite(tmp_path):
    out = tmp_path / "existing"
    out.mkdir()
    with pytest.raises(ScoreError, match="already exists"):
        render(SCORE, out)


def test_actual_audio(tmp_path):
    sf = os.environ.get("JENLOW_TEST_SOUNDFONT")
    if not sf:
        pytest.skip("Set JENLOW_TEST_SOUNDFONT to exercise native synthesis")
    assert Path(sf).is_file()
    assert shutil.which("fluidsynth") and shutil.which("ffmpeg")
    out = tmp_path / "audio"
    render(SCORE, out, soundfont=sf, stems=True)
    for name in ("score", "part-01", "part-02"):
        assert (out / (name + ".mp3")).stat().st_size > 1000
        with wave.open(str(out / (name + ".wav")), "rb") as wav:
            assert wav.getframerate() == 44100
            assert wav.getnframes() >= 44100 * 6
            assert any(wav.readframes(wav.getnframes()))
