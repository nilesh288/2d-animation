# words.json format

A JSON list of spoken words with timestamps in seconds from the start of the narration audio. Timestamps may come from an aligner, ASR model, or a chunk-level estimate; the file format alone does not guarantee alignment accuracy:

```json
[{"word": "Every", "start": 0.42, "end": 0.71}, {"word": "time", "start": 0.71, "end": 0.95}]
```

Also accepted: `{"words": [...]}` and faster-whisper / WhisperX style `{"segments": [{"words": [...]}]}`.
The words do not have to match the script exactly: the engine aligns the script to them (it tolerates mis-heard words, numbers spoken as words, and small omissions).
Use the SAME audio file for `--audio` that the timestamps came from.
