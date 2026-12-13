# Music Engine

Existing recognition services: Python/Audiveris OMR in omr-service and historical OCR/OMR bridge in scan-worker. The standalone Worker was removed from Cloudflare; do not redeploy it. Future integration uses a private authenticated interface. Existing tests remain executable. Real score recognition is not yet confirmed operational.

## Standalone audio processing

See [audio-service](audio-service/README.md) for local conversion, three-instrument separation, tempo/key analysis and audio-to-MIDI/MusicXML export. This component is independent of the frontend, gateway, database and OMR. Model/runtime provisioning and real inference verification remain release gates; no production deployment is claimed.
