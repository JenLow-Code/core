# Music Engine stabilization — 2026-12-01

**Scope:** One Music Engine in Core. Draft PR #7 only; no merge, deployment, app integration or database changes. Follow-up to VALIDATION-2026-12-01.md. General release remains NO-GO; controlled OMR recognition and playback passed. Measurements below are runner evidence, not a listening-quality certification.

## Evidence and code

- [Four fixed native OMR scans](https://github.com/JenLow-Code/core/actions/runs/46658956404)
- [Ground-truth score and actual MIDI/WAV playback](https://github.com/JenLow-Code/core/actions/runs/46659446099)
- [Download original calibration score + recovered playback artifact](https://github.com/JenLow-Code/core/actions/runs/46659446099/artifacts/15493907868)
- [Solo pitch, chord context, direct URL and ensemble benchmarks](https://github.com/JenLow-Code/core/actions/runs/46658633675)
- [18 audio unit tests](https://github.com/JenLow-Code/core/actions/runs/46659676682)
- [12 OMR unit tests](https://github.com/JenLow-Code/core/actions/runs/46659446064)
- [Container scan failure after parser fix](https://github.com/JenLow-Code/core/actions/runs/46658956423); that audit job logs failures but itself exits successfully.
- [Corrected container dependencies and authenticated scan gate](https://github.com/JenLow-Code/core/actions/runs/46660537056) — still running at review cutoff, not certified.
- [Existing PR](https://github.com/JenLow-Code/core/pull/7)

## OMR

1. Root cause of original 0/4 failures: indiscriminate rejection of standard MusicXML DOCTYPE. Fixed with defusedxml: declarations allowed, entities/external resolution forbidden, safe reserialization.
2. Missing MusicXML alter now means natural; preserve absolute written pitches and basic chromatic transposition/sounding MIDI. Use explicit GM metadata or recognized instrument label; unknown not silently piano. Regression tests passed.
3. Staff-line projection deskew handles modest rotations conservatively. Native actual recognition after changes: Chula 152 notes/19 measures; Allegretto 144/17; difficult JPG 393/17; degraded Allegretto 144/17 (previously 22/9). Counts not accuracy proof; Chula count changed by one.
4. User-suggested round-trip: independently specified 20-note original score, rendered using Verovio, PNG raster, real Audiveris image input, exact comparison of pitch/start/duration/staff. Clean 20/20, simulated rotated/blurred 20/20. Clean recovered events produced MIDI with 20 note-ons and a 44.1 kHz WAV, 547008 frames (12.404 seconds with synth tail; 100 BPM fallback). Original calibration and outputs stored as artifact. No physical phone photo or handwriting tested.
5. Docker still fails actual scan in old image, despite native working. New Dockerfile installs official pinned Debian package with dependencies instead of only extracting it, adds Java X11 libs; opt-in diagnostics only on trusted audit runner; replaced misleading CLI -help test with authenticated actual /v1/score test. Must verify new job before claiming container fixed. AGPL licence review required before commercial hosted use.

## Chords and tempo

Chroma alone loses register/root information. C6 and Am7 share pitch classes; added low-register evidence with modest 0.06 score boost and candidate alternatives. Controlled same-chroma test: C bass -> C6; A bass -> Am7; no bass -> ambiguous. Not proof against inversions. Real Blue Bossa still weak: 14/22 N, only first window unambiguous. Next: use separated accompaniment (piano/keys + bass), contextual transitions and beat/bar alignment; benchmark against time-aligned annotations rather than just reducing N. Published catalog 160 BPM C minor; detected 161.499 BPM C minor on 8s excerpt; tempo close, beat alignment unscored.

## Transcription

Use Basic Pitch polyphonic for keys; pYIN single dominant pitch for violin, bass, saxophone, trumpet by default when instrument known. Polyphonic override for chords/double stops. Range, voiced probability, amplitude gate, median smoothing and minimum note duration; false notes suppressed, rapid ornament/repeated-note risk. Sort note events chronologically.

Real isolated known-note tests, pitch duration fraction among predicted events (not recall of full sound):
- Violin A4: 23 events/71.8% -> 1 event/100%.
- Electric bass E2: 10 events/88.7% -> 1 event/100%.
- Saxophone A4: 1 event/100% -> 1 event/100%.
Source: VSCO2 CE Lily Lyons violin; ToneJS instrument sample library Karoryfer electric bass/sax, sample-source-info and CC attribution. No full solo melodic accuracy benchmark yet.

## Separation

Actual pinned Mega53 BS-RoFormer on CPU. Trio (4 sec real independent recordings mixed artificially) SI-SDR: voice 18.54 dB (+22.56 over mixture); piano 11.76 (+18.91); violin 2.13 (+1.22). Residual alternative mix - voice - piano = 17.38 dB (+15.25 vs violin model). Opt-in --trio-residual emits a separate alternative WAV ONLY when exclusive voice/piano/violin ensemble declared; not automatic substitution; not general violin isolation. Exact additive fixture tested. Real trio original model stems -> 17/19/1 predicted note events and combined MIDI/XML. Dedicated violin model still needed for general mix.

### Real five-instrument benchmark

JazzSAMBA Blue Bossa, preferred async recorded preview, 36–44s selected by max-min relative activity of five references before model inference. Public research recording, no redistributed song artifacts; source https://pnlong.github.io/jazzsamba-demo/ and https://zenodo.org/records/22943963. Trumpet is fifth instrument, no vocal in this recording. Bass type not independently confirmed in published ensemble; electric bass separately tested above. Not Hotel California. Preview MP3 references are independent and aligned, reference sum vs mixture SI-SDR 15.06 dB, not exact mix reconstruction.

| Stem | Mix SI-SDR | Extracted SI-SDR | Gain | Detected notes/onsets |
|---|---:|---:|---:|---:|
| Bass | -9.72 | 14.06 | +23.78 | 13 notes |
| Piano | -6.82 | 17.53 | +24.35 | 63 notes |
| Drums | -4.06 | 4.61 | +8.67 | 35 unclassified onsets |
| Alto sax | -2.36 | 8.49 | +10.85 | 10 notes |
| Trumpet | -12.20 | -3.49 | +8.71 | 6 notes |

All five stems 352800 frames per channel, 44.1 kHz; CPU 163.33 seconds including load; GPU not tested. Trumpet remains poor absolute separation despite improvement. Four pitched MIDI/XML plus combined arrangement generated FROM separated tracks of same recording. Drum notation/classification absent. Accuracy of predicted notes, listening quality, longer recordings and different genres unvalidated.

## Link ingestion

Canonical YouTube, YouTube Music, Spotify and Deezer track references parsed; require independently authorized source file or direct downloadable URL from operator allowlisted host. Actual network test fetched open electric bass WAV from pinned GitHub source and converted it (578816 stereo frames at 44.1kHz). No automatic arbitrary streaming-platform audio extraction implemented. Spotify policy forbids analyzing/AI ingesting Spotify content; YouTube API policy restricts download and separation, provider approvals necessary. Deezer/YouTube Music protected playback not assumed downloadable. No DRM circumvention or title-based substitution. Trusted local CLI only; public egress security and provider agreements still required.

## Next release gates

1. Pass real authenticated container OMR scan, then physical phone photos (including Je suis heureux) and complex scores, note-level comparison and licence review.
2. Benchmark harmonic-stem chord recognition against aligned chord annotations, add inversions/extended harmony and context. Target accuracy must be defined before release.
3. General dedicated violin and trumpet separator; compare multiple genres with objective metrics and human listening.
4. Full melodic performance annotation tests; distinguish note pitch, onset, duration, precision and recall; drum kit event classification and notation; accurate tempo maps, meter, transposing notation, hands.
5. RTX A4000 GPU benchmark, production-safe source handling and rights review. Decide which app surfaces features only after readiness.

No new engine, no production deployment. Audit and changes remain in the original branch.
