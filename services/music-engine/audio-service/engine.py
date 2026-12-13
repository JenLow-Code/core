"""Standalone local audio processing. No network, database or frontend calls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

RATE = 44100
MAX_SECONDS = 600
MODEL_VERSION = "v1.0.21"
MODEL_COMMIT = "ea7eb9c20ea0e3f94368a30fc1654b51cdd55789"
CONFIG = "mvsep_mega_model_bs_roformer_53_stems.yaml"
WEIGHTS = "mvsep_mega_model_bs_roformer_53_stems_v1.ckpt"
HASHES = {
    CONFIG: "7e198062a251587088adb91215a4f44ab59e67bd62fcc805cf54d6e7dfc51103",
    WEIGHTS: "c62820893bbf86d4e734f966bd142d9157cfc8bb8e79e9d8f9ea553f3ff3519f",
}
STEMS = {"violin": ("violin",), "piano": ("piano",), "voice": ("vocal", "vocals")}
ALL_STEMS = {**STEMS, "bass": ("bass",), "saxophone": ("saxophone",), "drums": ("drums",),
             "keys": ("keys",), "percussion": ("percussion",), "digital-piano": ("digital-piano",), "trumpet": ("trumpet",),
             "clarinet": ("clarinet",), "bassoon": ("bassoon",), "brass": ("brass",),
             "bowed_strings": ("bowed_strings",), "kick": ("kick",), "snare": ("snare",),
             "hh": ("hh",), "toms": ("toms",)}


class EngineError(RuntimeError):
    pass


def run(args, timeout=3600, cwd=None):
    try:
        p = subprocess.run([str(x) for x in args], cwd=cwd, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, errors="replace", timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise EngineError(f"Unable to execute {args[0]}: {exc}") from exc
    if p.returncode:
        raise EngineError(f"{args[0]} exited {p.returncode}: {p.stdout[-4000:]}")
    return p.stdout


def require_file(path):
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise EngineError(f"Local file not found: {path}")
    return path


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_wav(path, expected_frames=None):
    import numpy as np
    import soundfile as sf
    with sf.SoundFile(path) as f:
        if f.samplerate != RATE or f.channels != 2 or f.frames <= 0:
            raise EngineError(f"Expected nonempty stereo {RATE} Hz audio: {path}")
        if expected_frames is not None and f.frames != expected_frames:
            raise EngineError(f"Stem length mismatch: {path}: {f.frames} vs {expected_frames}")
        frames = f.frames
        peak = 0.0
        sumsq = 0.0
        for block in f.blocks(blocksize=65536, dtype="float32", always_2d=True):
            if not np.isfinite(block).all():
                raise EngineError(f"Nonfinite samples: {path}")
            peak = max(peak, float(np.max(np.abs(block))))
            sumsq += float(np.sum(block.astype("float64") ** 2))
    return {"frames": frames, "sample_rate": RATE, "channels": 2,
            "duration_seconds": frames / RATE, "peak": peak,
            "rms": (sumsq / (frames * 2)) ** 0.5}


def normalize(source, target):
    """Decode the first audio stream to a common timeline, no independent gain changes."""
    source = require_file(source)
    if source.stat().st_size > 1024 ** 3:
        raise EngineError("Input exceeds the 1 GiB local safety limit")
    run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-protocol_whitelist",
         "file,pipe", "-i", source, "-map", "0:a:0", "-vn", "-sn", "-dn",
         "-t", str(MAX_SECONDS + 1), "-ar", str(RATE), "-ac", "2",
         "-c:a", "pcm_f32le", target], timeout=180)
    info = inspect_wav(target)
    if info["frames"] > MAX_SECONDS * RATE:
        raise EngineError(f"Recording exceeds {MAX_SECONDS} seconds; not silently truncated")
    return info


class Mega53:
    """Adapter to the pinned, locally installed MSST inference runtime."""
    name = "mvsep-mega-53-v1"

    def __init__(self, runtime, models, python, device):
        self.runtime = Path(runtime).expanduser().resolve()
        self.models = Path(models).expanduser().resolve()
        self.python = str(require_file(python))
        self.device = device

    def verify(self):
        actual = run(["git", "-C", self.runtime, "rev-parse", "HEAD"], timeout=15).strip()
        if actual != MODEL_COMMIT:
            raise EngineError("MSST runtime commit does not match the reviewed model release")
        require_file(self.runtime / "inference.py")
        for filename, digest in HASHES.items():
            path = require_file(self.models / filename)
            if sha256(path) != digest:
                raise EngineError(f"Model integrity check failed: {filename}")

    def separate(self, mix, output):
        self.verify()
        # The release emits all 53 outputs, including overlapping instrument families.
        # Only the three explicitly requested instrument heads are exported by JenLow.
        command = [self.python, self.runtime / "inference.py", "--model_type", "bs_roformer",
                   "--config_path", self.models / CONFIG, "--start_check_point",
                   self.models / WEIGHTS, "--input_folder", mix.parent,
                   "--store_dir", output, "--pcm_type", "FLOAT",
                   "--filename_template", "{file_name}/{instr}", "--disable_detailed_pbar"]
        if self.device == "cpu":
            command.append("--force_cpu")
        elif self.device == "cuda":
            command += ["--device_ids", "0"]
            run([self.python, "-c", "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'"],
                timeout=60)
        run(command, cwd=self.runtime, timeout=7200)
        return output / mix.stem


def export_stems(source_dir, out, mixture, requested=None):
    results = {}
    for stem in (requested or STEMS):
        aliases = ALL_STEMS[stem]
        candidates = [source_dir / (alias + ".wav") for alias in aliases
                      if (source_dir / (alias + ".wav")).is_file()]
        if len(candidates) != 1:
            raise EngineError(f"Expected exactly one explicit {stem} output, found {len(candidates)}")
        info = inspect_wav(candidates[0], mixture["frames"])
        destination = out / (stem + ".wav")
        shutil.copyfile(candidates[0], destination)
        results[stem] = {**info, "file": destination.name, "start_sample": 0,
                         "sha256": sha256(destination), "needs_review": True}
    return results


def analyze(path):
    import librosa
    import numpy as np
    audio, sr = librosa.load(path, sr=22050, mono=True)
    if not np.isfinite(audio).all() or len(audio) < sr or float(np.max(np.abs(audio))) < 1e-5:
        return {"tempo_bpm": None, "beats_seconds": [], "key": None, "needs_review": True}
    tempo, beats = librosa.beat.beat_track(y=audio, sr=sr)
    bpm = float(np.asarray(tempo).reshape(-1)[0])
    beat_times = librosa.frames_to_time(beats, sr=sr).tolist()
    chroma = librosa.feature.chroma_cqt(y=audio, sr=sr).mean(axis=1)
    # Krumhansl-Schmuckler profile correlation, a global tonal estimate only.
    major = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
    minor = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
    keys = []
    if float(np.std(chroma)) > 1e-8:
        for mode, profile in (("major", major), ("minor", minor)):
            for root in range(12):
                score = float(np.corrcoef(chroma, np.roll(profile, root))[0, 1])
                keys.append((score, root, mode))
    keys.sort(reverse=True)
    key = None
    if keys and keys[0][0] >= 0.3:
        score, root, mode = keys[0]
        key = {"tonic": ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"][root],
               "mode": mode, "profile_correlation": score,
               "margin": score - keys[1][0]}
    return {"tempo_bpm": bpm if np.isfinite(bpm) and bpm > 0 else None,
            "beats_seconds": beat_times, "key": key, "needs_review": True}


def transcribe(path, out, notation=False, reference=None, instrument=None, method="auto"):
    from melodic import mono_notes, percussion_events
    import pretty_midi
    from notation import clock, retime_midi, write_score
    reference = reference or clock()
    name = instrument or path.stem
    if name in ("brass", "bowed_strings"):
        return {"needs_review": True, "warning": "Instrument-family stem: select a specific instrument before transcribing"}
    if name in ("drums", "percussion", "kick", "snare", "hh", "toms"):
        events = percussion_events(path)
        notes_path = out / (name + ".onsets.json")
        notes_path.write_text(json.dumps(events, indent=2), encoding="utf-8")
        return {"onsets": notes_path.name, "onset_count": len(events), "needs_review": True,
                "warning": "Unclassified percussive onsets only; no fabricated pitched notes or drum notation"}
    if method == "mono" or (method == "auto" and name in ("violin", "bass", "saxophone", "trumpet", "clarinet", "bassoon")):
        notes = mono_notes(path, name)
        midi = pretty_midi.PrettyMIDI()
        part = pretty_midi.Instrument(0)
        for start, end, pitch, amp in notes:
            part.notes.append(pretty_midi.Note(max(1, min(127, round(amp*127))), pitch, start, end))
        midi.instruments.append(part)
        actual_method = "pyin_monophonic"
    else:
        from basic_pitch.inference import predict
        _, midi, notes = predict(str(path))
        actual_method = "basic_pitch_polyphonic"
    midi_path = out / (name + ".mid")
    retime_midi(midi, name, reference).write(str(midi_path))
    events = [{"start_seconds": float(n[0]), "end_seconds": float(n[1]),
               "midi_pitch": int(n[2]), "amplitude": float(n[3]),
               "start_beats": float(n[0]) * reference["bpm"] / 60,
               "length_beats": (float(n[1])-float(n[0])) * reference["bpm"] / 60}
              for n in notes]
    events.sort(key=lambda e: (e["start_seconds"], e["midi_pitch"], e["end_seconds"]))
    notes_path = out / (name + ".notes.json")
    notes_path.write_text(json.dumps(events, indent=2, allow_nan=False), encoding="utf-8")
    result = {"midi": midi_path.name, "notes": notes_path.name, "note_count": len(events),
              "clock": reference, "method": actual_method, "needs_review": True}
    if notation and events:
        xml = out / (name + ".musicxml")
        write_score(midi_path, xml, [name])
        result["musicxml"] = xml.name
    elif notation:
        result["warning"] = "No notes detected; no score generated"
    return result


def process(source, output, operation, backend=None, notation=False, requested=None, instrument=None, method="auto", source_reference=None, trio_residual=False, drum_components=False, exclusive_residual=None):
    """Atomic job directory; incomplete jobs are not exposed as successful results."""
    requested = tuple(requested or STEMS)
    if len(set(requested)) != len(requested) or any(s not in ALL_STEMS for s in requested):
        raise EngineError("Unknown or duplicate stem")
    if trio_residual:
        if exclusive_residual or set(requested)!={"voice","piano","violin"}:
            raise EngineError("Trio residual requires an explicitly exclusive voice/piano/violin ensemble")
        exclusive_residual="violin"
    if (drum_components or exclusive_residual) and operation not in ("separate","all"):
        raise EngineError("Alternative stems require separation")
    exclusive_names={"voice","piano","violin","bass","saxophone","drums","trumpet","clarinet","bassoon"}
    if exclusive_residual and (exclusive_residual not in requested or len(requested)<2 or not set(requested)<=exclusive_names):
        raise EngineError("Residual requires the target and a declared complete, nonoverlapping instrument list")
    if drum_components and "drums" not in requested:
        raise EngineError("Drum alternatives require the drums stem")
    source = require_file(source)
    output = Path(output).expanduser().absolute()
    if output.exists() or output.is_symlink():
        raise EngineError("Output directory must not already exist")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".jenlow-", dir=output.parent) as tmp:
        work = Path(tmp)
        input_dir, publish = work / "input", work / "publish"
        input_dir.mkdir()
        publish.mkdir()
        mix = input_dir / "mix.wav"
        mixture = normalize(source, mix)
        report = {"schema_version": 1, "operation": operation, "status": "completed",
                  "input": {"sha256": sha256(source), **mixture}, "needs_review": True}
        if source_reference:
            report["source_reference"] = {**source_reference, "recording_identity_verified": False}
        if operation in ("separate", "all"):
            if backend is None:
                raise EngineError("A configured local separation model is required")
            # Full 53-stem float export + three delivered stems + working headroom.
            if shutil.disk_usage(work).free < mixture["frames"] * 2 * 4 * 60 + 512 * 1024 ** 2:
                raise EngineError("Insufficient temporary disk space for 53-stem inference")
            raw = work / "raw"
            raw.mkdir()
            raw_dir = backend.separate(mix, raw)
            report["stems"] = export_stems(raw_dir, publish, mixture, requested)
            report["model"] = backend.name
            report["model_release"] = MODEL_VERSION
            if exclusive_residual:
                from residual import candidate
                alternative=publish/(exclusive_residual+".residual.wav")
                metadata=candidate(mix,[publish/(s+".wav") for s in requested if s!=exclusive_residual],alternative)
                report.setdefault("alternative_stems",{})[exclusive_residual+"_residual"]={**metadata,
                    **inspect_wav(alternative,mixture["frames"]),"sha256":sha256(alternative),"start_sample":0}
            if drum_components:
                from residual import drum_component_candidate
                alternative=publish/"drums.components.wav"
                metadata=drum_component_candidate(raw_dir,alternative)
                report.setdefault("alternative_stems",{})["drums_components"]={**metadata,
                    **inspect_wav(alternative,mixture["frames"]),"sha256":sha256(alternative),"start_sample":0}
        if operation in ("normalize", "all"):
            shutil.copyfile(mix, publish / "mix.wav")
            report["normalized_audio"] = "mix.wav"
        if operation in ("analyze", "chords", "transcribe", "all"):
            report["analysis"] = analyze(mix)
        if operation in ("analyze", "chords", "all"):
            from chords import recognize
            chart = recognize(mix, report["analysis"]["beats_seconds"])
            chart["input_sha256"] = report["input"]["sha256"]
            chart["harmonic_source"] = "mix"
            # Prefer a separate accompaniment chart when both independent
            # keyboard and bass stems are available. Keep the mix chart for review.
            keyboard = next((publish/(s+".wav") for s in ("piano","keys","digital-piano")
                             if (publish/(s+".wav")).is_file()),None)
            bass = publish/"bass.wav"
            if keyboard is not None and bass.is_file():
                import numpy as np
                import soundfile as sf
                k,sr=sf.read(keyboard,dtype="float32",always_2d=True)
                b,br=sf.read(bass,dtype="float32",always_2d=True)
                if sr!=br or k.shape!=b.shape:
                    raise EngineError("Accompaniment stems do not share the mix timeline")
                acc=work/"accompaniment.wav"
                sf.write(acc,k+b,sr,subtype="FLOAT")
                (publish/"chords.mix.json").write_text(json.dumps(chart,indent=2,allow_nan=False),encoding="utf-8")
                chart=recognize(acc,report["analysis"]["beats_seconds"],bass_path=bass)
                chart["input_sha256"]=report["input"]["sha256"]
                chart["harmonic_source"]="separated_keyboard_and_bass"
            (publish / "chords.json").write_text(json.dumps(chart, indent=2, allow_nan=False), encoding="utf-8")
            report["chords"] = {"file": "chords.json", "segments": len(chart["segments"]), "harmonic_source":chart["harmonic_source"], "needs_review": True}
            if (publish/"chords.mix.json").is_file():
                report["chords"]["mix_file"] = "chords.mix.json"
        if operation in ("transcribe", "all"):
            paths = [publish / (stem + ".wav") for stem in requested] if operation == "all" else [mix]
            from notation import clock, combine
            bpm = report["analysis"]["tempo_bpm"]
            reference = clock(bpm if bpm is not None and 20 <= bpm <= 300 else None)
            report["transcriptions"] = {p.stem: transcribe(p, publish, notation, reference, instrument if operation == "transcribe" else p.stem, method) for p in paths}
            if operation == "all":
                report["arrangement"] = combine(publish, {k:v for k,v in report["transcriptions"].items() if "notes" in v}, reference, notation)
        (publish / "manifest.json").write_text(json.dumps(report, indent=2, allow_nan=False),
                                               encoding="utf-8")
        if output.exists() or output.is_symlink():
            raise EngineError("Output directory appeared while processing")
        publish.rename(output)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["normalize", "separate", "analyze", "chords", "transcribe", "all"])
    parser.add_argument("source")
    parser.add_argument("output", type=Path)
    parser.add_argument("--runtime", type=Path, default=os.getenv("JENLOW_MSST_RUNTIME"))
    parser.add_argument("--models", type=Path, default=os.getenv("JENLOW_MSST_MODELS"))
    parser.add_argument("--model-python", default=os.getenv("JENLOW_MSST_PYTHON", sys.executable))
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    parser.add_argument("--source-file", type=Path, help="Independently authorized local copy of referenced track")
    parser.add_argument("--media-url", help="Independently authorized direct media URL for reference track")
    parser.add_argument("--allow-media-host", action="append", default=[])
    parser.add_argument("--authorized-media", action="store_true", help="Confirm rights and provider permission for remote media")
    parser.add_argument("--stems", nargs="+", choices=list(ALL_STEMS))
    parser.add_argument("--drum-components",action="store_true",help="Export partial kit sum as separate alternative")
    parser.add_argument("--exclusive-residual",choices=list(ALL_STEMS),help="Assert requested stems exhaust the arrangement; export residual for chosen target")
    parser.add_argument("--trio-residual", action="store_true", help="Assert only voice/piano/violin are present; export a residual alternative without replacing the model stem")
    parser.add_argument("--instrument", choices=list(ALL_STEMS)+["mix"])
    parser.add_argument("--method", choices=["auto","mono","poly"], default="auto")
    parser.add_argument("--musicxml", action="store_true", help="Export provisional notation from MIDI")
    args = parser.parse_args()
    try:
        backend = None
        if args.operation in ("separate", "all"):
            if not args.runtime or not args.models:
                raise EngineError("Set --runtime and --models to the local MSST installation")
            backend = Mega53(args.runtime, args.models, args.model_python, args.device)
        if args.musicxml and args.operation not in ("all", "transcribe"):
            raise EngineError("--musicxml requires transcribe or all")
        from links import reference, download
        if args.source.startswith(("https://", "http://")):
            ref = reference(args.source)
            if args.source_file and args.media_url:
                raise EngineError("Choose one independent source")
            if not args.authorized_media:
                raise EngineError("Remote/reference ingestion requires explicit rights and provider permission")
            with tempfile.TemporaryDirectory(prefix="jenlow-ingest-") as tmp:
                if args.source_file:
                    source = args.source_file
                else:
                    media = args.media_url or (args.source if ref["service"] == "direct" else None)
                    if media is None:
                        raise EngineError(json.dumps(ref) + ": provide an authorized source file or direct media URL; protected streams are not extracted")
                    source = download(media, Path(tmp)/"media", args.allow_media_host)
                report = process(source, args.output, args.operation, backend, args.operation in ("transcribe", "all"), args.stems, args.instrument, args.method, ref, args.trio_residual, args.drum_components, args.exclusive_residual)
                # Reference is not proof of recording identity; user supplies corresponding audio.
                print(json.dumps(report, indent=2, allow_nan=False))
        else:
            if args.source_file or args.media_url:
                raise EngineError("Reference source options require a URL")
            print(json.dumps(process(args.source, args.output, args.operation, backend, args.operation in ("transcribe", "all"), args.stems, args.instrument, args.method, trio_residual=args.trio_residual, drum_components=args.drum_components, exclusive_residual=args.exclusive_residual), indent=2, allow_nan=False))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
