# Music Engine functional validation — 2026-12-01

**Release gate: NO-GO.** Existing single Music Engine in Core; no app integration, deployment, merge or production parser changes. Audio code tested at c74acf1; audit-only commits followed. Results are runner logs and controlled local tests, not human listening scores. All six capabilities were exercised independently.

## Evidence

- [13/13 audio unit tests](https://github.com/JenLow-Code/core/actions/runs/46652420131)
- [Initial real media audit](https://github.com/JenLow-Code/core/actions/runs/46653655803) — initial reporter failed after actual audio tests because a MIDI program was NumPy int32; corrected in audit only. Original separation stress fixture mistakenly used a string orchestra for piano and synthetic violin; not a valid instrument-quality benchmark.
- [Corrected real audio audit](https://github.com/JenLow-Code/core/actions/runs/46654424213)
- [Real three-source separation benchmark](https://github.com/JenLow-Code/core/actions/runs/46654562412)
- [Four direct Audiveris recognition attempts](https://github.com/JenLow-Code/core/actions/runs/46655593656)
- [Audiveris raw XML and safe normalization diagnosis](https://github.com/JenLow-Code/core/actions/runs/46655931749)
- [Historical OMR container runtime failure](https://github.com/JenLow-Code/core/actions/runs/46634756628) — image built and health succeeded; CLI help/startup timed out with exit 137. New Docker audit still building at review cutoff.

## Six capabilities

| Capability | Result | Evidence |
|---|---|---|
| Score recognition | FAIL | 0/4 original calls accepted; Audiveris 5.11.0 returns standard DTD, rejected by JenLow. Safe isolated diagnostic parses all four. |
| Separation | PARTIAL | Model installed and real inference executed, 3 synchronized WAV outputs. Voice +22.09 dB SI-SDR improvement, piano +17.26, violin -4.57. |
| Tempo/key/beat analysis | PARTIAL | Known 120 BPM returned 117.45, 15/16 pulses; Nutcracker excerpt 112.35 BPM, E minor (estimated). |
| Chords | PARTIAL | C-Am-F-G7: 8/8 interior windows correct. Real excerpt first 20 windows: 11 N. Ideal chroma 103/156 exact labels; all 53 mismatches flagged ambiguous, 96 total ambiguous. |
| Audio-to-notes | PARTIAL | 6/6 synthetic pitches/onsets within 150 ms. Actual voice 29 predicted notes, piano 135, A4 violin sample 23 fragmented notes including false pitches. Real accuracy not validated against human reference annotations. |
| Individual/combined notation | PARTIAL | Real audio MIDI and MusicXML exports; combined 3 independent sources 187 predicted notes, programs 53/0/40. Actual separated-song-to-score end-to-end accuracy not verified. |

### OMR root cause

All four raw exports contain standard MusicXML 4.0.3 DOCTYPE, no entity declaration; below 4 MB size limit. Existing parser rejects DOCTYPE indiscriminately. Isolated diagnostic with defusedxml (entities and external access forbidden) and reserialization parsed all four; no production fix made.

| Sample | Raw XML bytes | Notes (diagnostic) | Measures |
|---|---:|---:|---:|
| Chula | 65,272 | 151 | 19 |
| Allegretto | 63,173 | 144 | 17 |
| Allegretto simulated phone degradation | 14,575 | 22 | 9 |
| Difficult JPG | 156,983 | 393 | 17 |

Counts are not ground-truth accuracy. Degraded image produced dramatically fewer notes/measures than clean source. Additional local regression test of byte-identical OMR parser blob 81fa665424e36f1547000f6a4b50ec61fbe103ad: F-natural in G-major key signature expected MIDI 65, returned 66; tied G duration 4 beats correct; violin-labeled part incorrectly emits piano instrument events. Standard MusicXML DTD rejected. Direct Linux runtime works, Docker runtime not yet certified. No physical phone photo captured; published scans and simulated degradation used.

### Separation benchmark

Four seconds from independent real sources: Vocadito 10 voice (CC BY 4.0, https://zenodo.org/records/5557945); Lena Orsa Pistachio Ice Cream Ragtime (librosa example); Lily Lyons VSCO 2 CE A4 vibrato sample (CC0, https://github.com/sgossner/VSCO-2-CE). Artificial mixture, not a naturally performed ensemble. Exact pinned model weights verified by adapter.

| Stem | Mixture SI-SDR dB | Extracted SI-SDR dB |
|---|---:|---:|
| Voice | -3.93 | 18.16 |
| Piano | -7.11 | 10.15 |
| Violin | 0.77 | -3.80 |

163.87 seconds CPU (including model load); GPU not tested. No human listening or full-song validation. The first stress run also produced all three WAVs but used mislabeled/synthetic references and is not included in final quality assessment.

### Other limitations

- YouTube URL https://www.youtube.com/watch?v=X3_VQHd6YN4 submitted to CLI: exit 1, local file not found. URL ingestion is unimplemented, not a separation-model defect.
- Note JSON is emitted reverse chronologically in tested cases; sort and preserve exact timing before integration.
- Fixed tempo, provisional 4/4 meter, quantized notation, no validated expressive tempo map, hands, dynamics or lyrics.
- No public release before licensing review and target-host GPU test.
- No frontend, gateway, database or production deployment changes. Existing branch remains draft PR #7.

## Prioritized remediation (not yet implemented)

1. Safely normalize trusted Audiveris XML while forbidding entities and external access; correct natural accidentals and instrument metadata; retest clean and genuine phone photographs plus Docker runtime.
2. Dedicated violin model / suitable model selection; benchmark voice, piano and violin against multiple real reference stems and listening tests; GPU throughput.
3. Instrument-aware transcription, especially violin pitch tracking, note segmentation and false pitches; annotate accuracy and verify actual separation-to-score pipeline.
4. Improve chord bass/root and harmonic context, beat timing and confidence; benchmark against annotated real songs.
5. Define common note/score contract and test combined playback with tempo/meter; decide app placement only after validation.
6. Implement authorized URL import only if required and compatible with source terms; local upload already works.

No claim of operational release readiness.
