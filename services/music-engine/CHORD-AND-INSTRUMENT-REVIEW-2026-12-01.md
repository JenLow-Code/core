# Music Engine — chord review and instrument comparison (2026-12-01)

Single Music Engine in Core; original draft PR #7. No frontend, gateway, database, deployment or application placement changes.

## Chord choices and feedback

- Bass evidence ranks candidate chords but does not clear equal/near-equivalent harmonic ambiguity. C6 and Am7/C remain offered with a C bass, Am7 and C6/A with an A bass.
- Candidate records expose harmonic/rank scores (heuristics, not probabilities), optional slash bass, alternatives, review_required, selected_label=null. Extended ninths and selected altered dominants/thirteenths are included.
- A local review event retains the original ranked candidates, a selected/custom/unresolved chord and a stable chart hash and segment ID. Learning opt-in defaults false; no audio, account identity or remote upload, no automatic training. Actual user feedback collection, consented shared storage, quality review and held-out model evaluation are future work. The workflow demonstrates an automated selection event, not an actual musician annotation.
- When both keyboard and bass are separated, all produces accompaniment-based and full-mix chord charts. The first is experimental, not proven more accurate.

[23 audio unit tests, including chord alternatives, extended ninth and feedback](https://github.com/JenLow-Code/core/actions/runs/46663030291). New optional export tests are a subsequent commit; verification pending at report cutoff.

## Actual annotated jazz chord audit

[Run 46663655978](https://github.com/JenLow-Code/core/actions/runs/46663655978). JazzSAMBA Blue Bossa, 36–44 seconds; preview aligned with full recording by correlation 0.99999994, offset zero. Reference lead-sheet chord annotations matched at segment midpoints; exact root/quality labels, not a frame-level or general jazz accuracy measure.

| Audio | Exact first candidate | Reference chord included in candidates |
|---|---:|---:|
| Full mix | 0/22 | 1/22 |
| Independent original piano + bass | 0/22 | 1/22 |

Estimated accompaniment comparison (same recording, separate workflow): 11/22 no chord, 18/22 ambiguous; full mix 12/22 no chord, 21/22 ambiguous. These are coverage measures only; not accuracy. Reference accompaniment 9/22 no chord but still poor exact labels. A written lead-sheet chord may differ from an actual voicing, and the current beat-sized chroma templates do not reliably infer the underlying progression. One reference altered chord G7#5 is not in the current vocabulary. Do not treat more candidate labels as improvement by itself. Next: longer contextual windows, chord-change detection, bass/root versus passing tones, inversions/omissions, independent learned chord recognizer benchmark. Never tune and certify on the same excerpt.

## Real Bach10 quartet: Ach Gott und Herr

[Run 46663030509](https://github.com/JenLow-Code/core/actions/runs/46663030509). Research dataset by Duan and Pardo (https://labsites.rochester.edu/air/resource.html); pinned GitHub mirror. Violin, clarinet, saxophone, bassoon. 2–10s, all 352800 samples/channel at 44.1 kHz. Reference sum aligns very well with mixture (79.35 dB SI-SDR). CPU runtime 93.92 sec including model load.

| Candidate | SI-SDR dB | Improvement vs original mixture |
|---|---:|---:|
| Violin direct | 7.58 | +12.84 |
| Violin bowed strings | 7.11 | +12.37 |
| Violin closed-quartet residual | -3.43 | +1.83 |
| Saxophone direct | -1.67 | +2.59 |
| Saxophone closed-quartet residual | -2.76 | +1.50 |
| Clarinet direct | 6.50 | +10.95 |
| Bassoon direct | 0.52 | +5.82 |

Violin clean-reference and separated-stem pYIN transcription both produce 11 pitches, identical ordered sequence [67,69,71,72,74,72,71,69,71,72,69]. Saxophone: clean 11 predicted notes; separated 6, with incorrect pitches. Comparison of two inferences, not ground-truth note annotations or timing accuracy. No listening validation. Direct violin is best of tested candidates on this quartet; residual not a general solution. Saxophone fails to generalize from previous Blue Bossa success.

## Blue Bossa alternatives: same eight-second jazz excerpt

Actual Mega53 inference. CPU runtime 162.49s. Original bass/piano/sax metrics reproduced.

| Drums candidate | SI-SDR dB | Gain vs original mix |
|---|---:|---:|
| Mega53 direct drums | 4.61 | +8.67 |
| Mega53 partial kit component sum (kick/snare/hi-hat/toms) | 7.46 | +11.53 |
| HTDemucs research comparator | 14.07 | +18.13 |
| Equal-weight Mega53/HTDemucs blend | 11.20 | +15.26 |
| Closed-quintet residual | 15.11 | +19.17 |

| Trumpet candidate | SI-SDR dB | Gain vs original mix |
|---|---:|---:|
| Direct trumpet | -3.49 | +8.71 |
| Broad brass head | -1.00 | +11.20 |
| Closed-quintet residual | -14.81 | -2.61 |

Drum component sum and declared complete nonoverlapping ensemble residual are now opt-in alternative exports (original retained). Partial kit sum may miss cymbals and contain overlapping energy; residual is all unaccounted sound, not identified instrument. Do not use reference-based oracle selection in live processing. HTDemucs was research-only; its pretrained weights have unresolved commercial licensing, not a new production dependency. Trumpet not solved: test a genuinely instrument-conditioned model such as AudioSep/Banquet after reviewing weights and licences; no claim that either is proven superior. Drum kit classification/notation is separate and still not implemented.

## Release status

Chord review contract implemented and tested; real jazz chord accuracy remains a NO-GO. Drum alternatives promising on one reference, violin promising on quartet but saxophone and trumpet not reliable. Continue multi-genre test sets, note annotations and listening before release. Latest prior Docker OMR test [46660537056](https://github.com/JenLow-Code/core/actions/runs/46660537056) failed package post-installation (exit status 3); native OMR results remain valid, container not certified. No new application connection, no merge.
