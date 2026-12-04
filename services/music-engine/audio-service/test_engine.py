import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import shutil
import numpy as np
import soundfile as sf
from engine import EngineError, RATE, export_stems, inspect_wav, process


class FakeBackend:
    """Fixture adapter only. This does not test neural separation accuracy."""
    name = "test-fixture"

    def separate(self, mix, output):
        result = output / "mix"
        result.mkdir()
        for name in ("violin", "piano", "vocal"):
            shutil.copyfile(mix, result / (name + ".wav"))
        return result


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required")
class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.wav"
        t = np.arange(24000) / 24000
        sf.write(self.source, 0.2 * np.sin(2 * np.pi * 440 * t), 24000)

    def test_normalize_real_audio(self):
        output = self.root / "normal"
        report = process(self.source, output, "normalize")
        self.assertEqual(report["input"]["frames"], RATE)
        self.assertEqual(inspect_wav(output / "mix.wav")["channels"], 2)
        self.assertTrue((output / "manifest.json").is_file())

    def test_three_named_synchronized_exports(self):
        output = self.root / "stems"
        report = process(self.source, output, "separate", FakeBackend())
        self.assertEqual(set(report["stems"]), {"violin", "piano", "voice"})
        for entry in report["stems"].values():
            self.assertEqual(entry["frames"], RATE)
            self.assertEqual(entry["start_sample"], 0)
            self.assertTrue((output / entry["file"]).is_file())

    def test_no_model_no_fake_output(self):
        output = self.root / "failed"
        with self.assertRaises(EngineError):
            process(self.source, output, "separate")
        self.assertFalse(output.exists())

    def test_other_is_not_violin(self):
        raw = self.root / "raw"
        raw.mkdir()
        with self.assertRaisesRegex(EngineError, "violin"):
            export_stems(raw, self.root, {"frames": RATE})

    def test_mismatch_rejected(self):
        raw = self.root / "raw"
        raw.mkdir()
        sf.write(raw / "violin.wav", np.zeros((RATE - 1, 2)), RATE)
        with self.assertRaisesRegex(EngineError, "length mismatch"):
            export_stems(raw, self.root, {"frames": RATE})

    def test_existing_output_preserved(self):
        output = self.root / "exists"
        output.mkdir()
        with self.assertRaises(EngineError):
            process(self.source, output, "normalize")

    def test_failed_backend_no_partial_publish(self):
        output = self.root / "failed"
        with patch.object(FakeBackend, "separate", side_effect=EngineError("model failed")):
            with self.assertRaises(EngineError):
                process(self.source, output, "separate", FakeBackend())
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()


class ResidualTests(unittest.TestCase):
    def test_exact_additive_fixture_and_timeline(self):
        from residual import candidate
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            t=np.arange(4410)/RATE
            a=np.column_stack([.2*np.sin(t*440*2*np.pi)]*2)
            b=np.column_stack([.2*np.sin(t*330*2*np.pi)]*2)
            c=np.column_stack([.2*np.sin(t*550*2*np.pi)]*2)
            for name,data in (("mix",a+b+c),("a",a),("b",b)):
                sf.write(root/(name+".wav"),data,RATE,subtype="FLOAT")
            candidate(root/"mix.wav",[root/"a.wav",root/"b.wav"],root/"res.wav")
            recovered,sr=sf.read(root/"res.wav")
            self.assertEqual(sr,RATE)
            self.assertTrue(np.allclose(recovered,c,atol=1e-6))


class DrumCandidateTests(unittest.TestCase):
    def test_components_sum_without_independent_normalization(self):
        from residual import drum_component_candidate
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            parts=[]
            for i,name in enumerate(("kick","snare","hh","toms")):
                data=np.full((100,2),.02*(i+1),dtype=np.float32)
                parts.append(data)
                sf.write(root/(name+".wav"),data,RATE,subtype="FLOAT")
            metadata=drum_component_candidate(root,root/"combined.wav")
            data,sr=sf.read(root/"combined.wav")
            self.assertTrue(np.allclose(data,sum(parts),atol=1e-6))
            self.assertEqual(metadata["method"],"partial_kit_component_sum")
    def test_component_timeline_mismatch_rejected(self):
        from residual import drum_component_candidate
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i,name in enumerate(("kick","snare","hh","toms")):
                sf.write(root/(name+".wav"),np.zeros((100+i,2)),RATE,subtype="FLOAT")
            with self.assertRaises(ValueError):drum_component_candidate(root,root/"combined.wav")
