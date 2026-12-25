---
name: speech-to-text
description: Builds transcription pipelines with OpenAI speech-to-text (gpt-4o-transcribe, gpt-4o-mini-transcribe, gpt-4o-transcribe-diarize, whisper-1) and local Whisper via faster-whisper or whisper.cpp - ffmpeg audio prep, chunking long files under the 25 MB limit, word and segment timestamps, speaker diarization, vocabulary prompts, SRT/VTT subtitles, and WER measurement. Use when asked to transcribe audio or video, add subtitles or captions, label who said what, transcribe offline or on-device, or improve transcription accuracy on names and jargon.
license: MIT
---

# Speech to text

Done well means: audio is normalized before transcription, the model is chosen for the
need (accuracy, timestamps, speakers, privacy, cost), long files are chunked on silence
with no lost or duplicated words at boundaries, and accuracy is measured with WER on a
sample against a human reference.

## Choose the engine

| Need | Default |
|---|---|
| Best hosted accuracy, plain transcript | `gpt-4o-transcribe` (cheaper: `gpt-4o-mini-transcribe`) |
| Speaker labels from the API | `gpt-4o-transcribe-diarize` with `response_format="diarized_json"` |
| Word-level timestamps from the API | `whisper-1` with `verbose_json` + `timestamp_granularities` |
| Audio must not leave the machine, or no network | faster-whisper (GPU/CPU) or whisper.cpp (CPU, Apple Silicon) |
| Word timestamps + diarization locally | WhisperX (alignment) + pyannote diarization |
| Live captions while someone speaks | Realtime transcription (`$openai-realtime-voice`) |

Audio of people is personal data. Confirm the user may process it, and with a third-party
API, that participants consented and the data policy allows it. Hosted APIs need network;
in a Codex sandbox ask before uploading anything.

## Prepare audio

```bash
ffprobe -hide_banner input.mp4                                  # duration, codecs, channels
ffmpeg -i input.mp4 -vn -ac 1 -ar 16000 -c:a pcm_s16le clean.wav          # local models
ffmpeg -i input.mp4 -vn -ac 1 -ar 16000 -c:a libopus -b:a 32k clean.ogg  # small upload
```

- Mono 16 kHz is what Whisper-family models consume; higher rates only add size.
- Opus at 24-32 kbps keeps a 2-hour meeting well under 25 MB.
- Stereo call recordings with one speaker per channel: transcribe each channel separately
  (`-af "pan=mono|c0=c0"`) for free, perfect diarization.
- Loudness normalize very quiet recordings (`-af loudnorm`); do not apply aggressive noise
  reduction, which often hurts accuracy.

## OpenAI API

```python
from openai import OpenAI
client = OpenAI()

with open("clean.ogg", "rb") as f:
    tx = client.audio.transcriptions.create(
        model="gpt-4o-transcribe",
        file=f,
        language="en",                                         # skip auto-detect errors
        prompt="Speakers discuss Kubernetes, Istio, and the Acme Payments API.",
    )
print(tx.text)
```

- `prompt` biases spelling of names and jargon; keep it short and factual. Not supported
  by the diarize model.
- File limit is 25 MB per request. Longer audio: split on silence (below) and pass the
  previous chunk's last sentence as `prompt` for continuity.
- `response_format`: `json`/`text` for gpt-4o models; `srt`, `vtt`, `verbose_json` for
  `whisper-1`.

Word timestamps (whisper-1):

```python
tx = client.audio.transcriptions.create(
    model="whisper-1", file=open("clean.ogg", "rb"),
    response_format="verbose_json", timestamp_granularities=["word", "segment"],
)
words = [(w.word, w.start, w.end) for w in tx.words]
```

Diarization:

```python
tx = client.audio.transcriptions.create(
    model="gpt-4o-transcribe-diarize", file=open("meeting.ogg", "rb"),
    response_format="diarized_json", chunking_strategy="auto",
)
for seg in tx.segments:
    print(seg.speaker, seg.start, seg.end, seg.text)
```

Set `chunking_strategy` for anything over about 30 seconds. To map speakers to names,
pass up to four 2-10 second reference clips as `known_speaker_names` and
`known_speaker_references` (via `extra_body` if the SDK version lacks the parameters).

## Local Whisper

```python
from faster_whisper import WhisperModel

model = WhisperModel("large-v3", device="cuda", compute_type="float16")
# CPU: device="cpu", compute_type="int8"; faster option: "large-v3-turbo" or "distil-large-v3"
segments, info = model.transcribe("clean.wav", language="en", beam_size=5,
                                  vad_filter=True, word_timestamps=True,
                                  initial_prompt="Kubernetes, Istio, Acme Payments")
for s in segments:                      # generator: iterate to actually run
    print(f"[{s.start:.2f} -> {s.end:.2f}] {s.text}")
```

whisper.cpp for CPU/Metal: build, fetch a ggml model, then
`./build/bin/whisper-cli -m models/ggml-large-v3-turbo.bin -f clean.wav -l en -osrt -ovtt`.

Model downloads need network once; then cache them (`HF_HOME`) for offline runs.

## Chunking long audio

1. Detect silences: `ffmpeg -i clean.wav -af silencedetect=noise=-35dB:d=0.6 -f null - 2>&1 | grep silence_end`.
2. Cut at the silence nearest each target length (about 10 minutes, under 25 MB).
3. Transcribe chunks (parallel is fine), then offset each chunk's timestamps by its start time.
4. Never cut mid-word on fixed boundaries; that drops or doubles words at every seam.

## Subtitles

Turn segments or words into SRT/VTT with readable line lengths (bundled, stdlib only):

```bash
python3 scripts/segments_to_subtitles.py segments.json --format srt --max-chars 42 --max-duration 6 > out.srt
python3 scripts/segments_to_subtitles.py segments.json --format vtt > out.vtt
```

Input is a JSON list of `{"start", "end", "text"}` (or an object with `segments` or
`words`, as returned by the APIs above). Captions are split at 42 characters per line,
2 lines, and 6 seconds maximum; it exits non-zero on overlaps or invalid times.

## Measuring accuracy

- Hand-correct 10-15 minutes of representative audio as the reference.
- WER = (substitutions + deletions + insertions) / reference words, after normalizing case,
  punctuation and numbers (`jiwer` with a normalizing transform).
- Report WER per condition (clean vs phone audio, accents) and the error on key terms
  (product names), which matters more than the overall rate.

## Gotchas

- Whisper hallucinates text on silence or music ("Thanks for watching"). Use VAD
  (`vad_filter=True`) and drop segments with very low average log-probability.
- Auto language detection on the first 30 seconds fails on code-switched or late-starting
  audio; set `language` when known.
- Speaker labels are arbitrary (`A`, `SPEAKER_00`) and not stable across chunks unless
  known-speaker references are used; reconcile before showing names.
- Timestamps drift after concatenation if chunk offsets use planned instead of actual cut times.
- Do not keep raw recordings longer than the user's retention policy; delete only after
  the user confirms.

## Report template

```markdown
**Input:** board-meeting.mp4 (1h52m, stereo 48 kHz) -> mono 16 kHz opus, 11 chunks on silence
**Engine:** gpt-4o-transcribe-diarize (consent confirmed by user) | language en
**Output:** transcript.md (speaker-labelled), board.srt (1,804 cues)
**Accuracy:** WER 6.8% on a 12-minute hand-checked sample; product names 2 errors / 41
**Review needed:** 03:12-03:40 overlapping speech, speakers B/C uncertain
```
