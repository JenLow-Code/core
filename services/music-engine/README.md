# Music Engine

Sources existantes de reconnaissance musicale : OMR Python/Audiveris dans omr-service, bridge OCR/OMR historique dans scan-worker. Le Worker autonome a été retiré de Cloudflare ; ne pas le redéployer. L'intégration future passe par une interface privée authentifiée du Music Engine. Les tests existants restent exécutables. Aucun moteur audio complet ni reconnaissance réelle de partition n'est déclaré opérationnel.

## Standalone score-to-audio (issue #5)

The new local CLI lives in `omr-service/render_score.py`. It is independent of
Network, gateways, authentication, databases and storage. Nothing is deployed.
The existing private OMR route remains unchanged in scope; the retired public
Worker must not be reactivated.

From `services/music-engine/omr-service`:

```bash
python -m pip install -r requirements-dev.txt
python render_score.py original.musicxml ./rendered --soundfont /path/to/GM.sf2 --stems
python render_score.py original.png ./scanned --soundfont /path/to/GM.sf2 --tempo 60 --stems
python -m pytest -q tests
```

For audio, install FluidSynth and FFmpeg and provide a legally usable GM
SoundFont. With no SoundFont, the CLI emits MIDI only. Images and PDF require
a locally installed Audiveris with Xvfb (see omr-service README and Dockerfile).
A PDF with multiple separate OMR exports is rejected rather than silently
discarding pages. Native MusicXML and MXL bypass recognition.

Outputs: original/transcribed MusicXML, type-1 MIDI (separate instrument parts),
optional mix WAV and MP3, optional numbered instrument MIDI/audio stems, and
manifest with tempo map, program assignments, note counts and review warnings.
Output is staged before publication; an existing destination is not overwritten.
Scanned sources are always marked needs_review. No notes come from a language
model. Missing initial tempo requires an explicit override; unknown instruments
require a valid MusicXML MIDI program. Dynamics/articulations are reported but
not rendered. Repeats/navigation, unpitched percussion, transposition, grace
notes, ornaments, microtones and overlapping same-pitch events are rejected
rather than silently guessed. The score is a reference playback, not a human
performance. Limits: 15 pitched parts, 20,000 events, 10 minutes.

To run native audio integration tests:
```bash
JENLOW_TEST_SOUNDFONT=/path/to/GM.sf2 python -m pytest -q tests/test_render_score.py
```

The test score is original and contains violin, grand-staff piano, chords,
rests, explicit pitch, tempo changes and a tie. Actual image/PDF recognition,
Docker build, broader musical notation and commercial license review must still
be verified before production integration. This is a staged implementation,
not a claim that the full OMR/audio chain has passed end-to-end.
