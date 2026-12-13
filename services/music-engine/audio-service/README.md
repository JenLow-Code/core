# JenLow Music Engine — standalone audio processing

No frontend, API gateway, Supabase, Cloudflare deployment, OMR or scanner changes.
This is a local Python CLI/library for authorized local audio/video files, not a
public HTTP endpoint. No paid processing API and no upload to third parties.

## Setup

Python 3.10/3.11, FFmpeg on PATH, git. From this directory:

    python -m venv .venv
    # Activate the virtual environment appropriate for your OS.
    python -m pip install -r requirements.txt
    python -m unittest -v

Optional audio-to-MIDI / provisional MusicXML (install in a clean Python 3.10/3.11 environment):

    python -m pip install -r requirements-transcription.txt

## Local operations

    python engine.py normalize recording.mp4 outputs/normalized
    python engine.py analyze recording.wav outputs/analysis
    python engine.py transcribe piano.wav outputs/midi --musicxml

The input must be a local file you have permission to process. No YouTube URL
retrieval is implemented. Stereo 44.1 kHz float WAV is the common timeline;
mono is duplicated, multichannel audio is downmixed. Input is limited to 600
seconds and 1 GiB. No per-stem normalization. Each successful job produces
manifest.json and is published only after all requested operations complete.
The destination must not already exist.

## Real violin, piano and voice separation

Selected model: MVSep Mega 53 stems v1, BS-RoFormer, by ZFTurbo. This is a genuine
multi-instrument model, including violin, piano and vocal heads, NOT Demucs
"other" renamed as violin. Model author declares MIT licensing of these weights:
https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/245
Release: https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21

Provision a separate trusted runtime checkout (avoid mixing its training
dependencies with Basic Pitch):

    git clone https://github.com/ZFTurbo/Music-Source-Separation-Training.git
    git -C Music-Source-Separation-Training checkout ea7eb9c20ea0e3f94368a30fc1654b51cdd55789

Set up the upstream inference environment following its installation instructions.
Its full requirements contain training/GUI packages and are not an optimized
inference lockfile; installing that environment is a remaining validation step.
Use a matched PyTorch/torchaudio CUDA build on the GPU host.
Download the YAML and checkpoint assets from the pinned release above to a
local model folder. The adapter verifies both exact SHA-256 digests before
loading; only trust the pinned upstream code and checkpoint. The checkpoint is
a PyTorch pickle, so never substitute untrusted weights. Model assets are not
committed to GitHub. Download once during provisioning; subsequent inference
does not require a paid API.

    python engine.py separate recording.wav outputs/stems --runtime /path/to/Music-Source-Separation-Training --models /path/to/models --model-python /path/to/msst/venv/bin/python --device cuda

On Windows use the separate runtime's Scripts/python.exe path. Use --device
cpu for CPU-only runs or auto to defer device choice to upstream. The model
author recommends >=16 GB VRAM even for batch size 1; the RTX A4000 is at
the recommended minimum, so successful inference and speed are not guaranteed.

Exports violin.wav, piano.wav and voice.wav with matching sample count and
sample rate. Start sample is zero on the decoded mix timeline; duration checks
do not establish perceptual alignment. Missing stems or wrong lengths fail
rather than inventing tracks. The 53-head upstream implementation writes all
heads temporarily, then the service retains only the requested three. Temporary
disk usage can be substantial. The stems do not necessarily reconstruct the
mixture and may contain bleed, overlap or artifacts. Silent stems are reported
with peak/RMS, not proof of absence. A digital piano might be assigned to its
separate digital-piano head; this version does not merge overlapping heads.

Run all operations together with:

    python engine.py all recording.wav outputs/full --runtime /path/to/MSST --models /path/to/models --model-python /path/to/python --device cuda --musicxml

Basic Pitch returns estimated MIDI and timestamped note events per stem.
MusicXML is an approximate MIDI-to-score conversion, not verified engraving.
Tempo and global key are estimates (not a chord progression); meter, chord
recognition and pitch accuracy remain unvalidated. No music generation.

## Verification and release gate

The unit tests use a synthesized waveform and a fake separation adapter to
exercise conversion, export naming, exact length, error paths and atomic
publication. They do NOT validate the neural model. Before declaring real
separation operational, provision the exact model and runtime, run a licensed
recording containing independently available violin, piano and vocal references,
listen to each stem, measure separation and verify timing; run MIDI and MusicXML
on known notes; record device, memory, wall time and model hashes. Review all
dependency and model licensing before public/commercial deployment. Do not
connect to Network until separately requested.

## Chord recognition and shared notation

Run `python engine.py chords recording.wav outputs/chords` for a synchronized chord chart independent of separation. `analyze` and `all` also produce `chords.json` with time ranges, labels, similarity and ambiguity flags. Major/minor, suspended, diminished, augmented, sixth and selected seventh chords are supported; N means no reliable chord. This is a local harmonic chroma/template estimator, not a trained Chordify-equivalent model. Inversions, extended jazz voicings, meter and chord accuracy on real songs remain unvalidated.

`transcribe` and `all` now export MusicXML by default (the existing --musicxml flag remains accepted). All separated tracks share a common clock based on estimated tempo, or a marked 120 BPM fallback, and provisional 4/4 meter. Each nonempty stem gets its own MIDI and MusicXML plus unquantized note-event JSON in seconds and beats. `all` also creates arrangement.mid, arrangement.musicxml and arrangement.notes.json, containing named parts and shared timing. Silent/unrecognized parts are retained in JSON and omitted from notation rather than inventing notes. MusicXML is quantized to a provisional sixteenth/triplet grid and contains no external DTD; it is intended for the existing standard notation import path, not a new frontend. Piano hand separation, rubato/tempo maps, key spelling, dynamics, lyrics, ornaments, and exact rhythmic engraving are not guaranteed. The original waveform and timestamped predictions remain the reference. No product placement, service deployment or app integration has been decided.

Synthetic tests check the chord templates, one generated audio chord, shared MIDI timing and separate score parts. They do not prove neural transcription accuracy or real-song chord accuracy.

## Stabilization additions

`--stems voice piano bass saxophone drums` chooses explicit model heads; keys, digital-piano, percussion are separate heads and may overlap. `--instrument violin|bass|saxophone` selects the local pYIN single-pitch estimator by default; `--method poly` restores Basic Pitch for double-stops or polyphonic material. This is not a dedicated violin separation model. Drums/percussion get unclassified onset events only, not pitched MIDI. Bass-aware harmony provides alternatives, not certainty.

## Link ingestion (local CLI)

YouTube, YouTube Music, Spotify and Deezer canonical track/video URLs are recognized as references. Example: `python engine.py analyze 'https://www.youtube.com/watch?v=nr7238qgtJM' outputs/link --authorized-media --source-file authorized.wav`. A direct authorized file URL can be downloaded using `--media-url` and operator `--allow-media-host`. Direct public HTTPS file URLs are supported with the same authorization flag. No DRM circumvention, stream ripping, title-based substitution, playlists or short-link redirects. Spotify's developer policy explicitly prohibits analysis and AI ingestion of Spotify content; YouTube API terms restrict downloading/separation. Provider permission and rights are required. No claim that direct playback links supply audio. Public deployment requires an isolated egress proxy with DNS pinning and a rights review; this CLI is not a public download service.

`--trio-residual` is an explicit opt-in for a confirmed exclusive voice+piano+violin recording. It exports `violin.residual.wav` alongside the original violin model output, not as an automatic replacement. Residual means all audio not accounted for by the other two estimates, including bleed, other instruments and reverberation. It improved the benchmark's violin SI-SDR from 2.13 dB to 17.38 dB on one artificial three-source fixture; no broad quality guarantee. Select the preferred stem after review; current `all` transcribes original model stems, not the alternative.

## Musician-controlled chord review

`chords.json` v3 ranks candidates using harmonic and bass evidence, retains identical/near-equivalent pitch-class alternatives (including slash bass when supported), marks unresolved ambiguity and never selects a final chord on the musician's behalf (`selected_label: null`). Scores are heuristic, not confidence percentages. With `all` and bass + piano/keys stems, the engine produces an accompaniment-based chart alongside the original mix chart. This is an experimental comparison, not validated superiority. `python feedback.py chords.json chord-000000 'Am7/C' review.json` writes a local correction event; custom and unresolved decisions are allowed. Learning is opt-in via `--allow-learning`. No audio or identity in this event, no upload, no automatic retraining, no database integration. Future offline learning requires licensed/consented annotations, quality review and held-out evaluation. A chord interpretation is not necessarily universal ground truth.

Extended ninths, added ninths, selected altered dominants and thirteenths are candidate templates, not verified jazz chord recognition. Additional explicit Mega53 heads are available for comparison. Brass and bowed_strings are family stems and require instrument selection before notation; individual kick, snare, hi-hat and toms provide only unclassified onset events for now. Clarinet/bassoon use instrument-specific monophonic tracking and GM programs. The research comparison workflow evaluates component sums, exclusive-ensemble residuals and an optional research-only HTDemucs drum comparator; do not auto-select a winner using reference audio unavailable in real jobs or bundle research weights without licensing clearance.

## Drum and known-ensemble alternative exports

Use `--drum-components` with a drums stem to retain a partial kit sum (kick/snare/hi-hat/toms) as `drums.components.wav`; not a complete kit guarantee. Use `--exclusive-residual drums` only when explicitly declaring that the requested nonoverlapping stems exhaust the actual arrangement, for example `--stems bass piano drums saxophone trumpet`. It exports `drums.residual.wav` without replacing the original. Unknown sources and model errors contaminate residuals; do not assume the alternative is better on other recordings. The old `--trio-residual` remains compatible. Actual transcription continues to use the original model stem unless the musician separately selects the alternative. The HTDemucs research comparator is not included in production dependencies; its weights require commercial licensing clarification.
