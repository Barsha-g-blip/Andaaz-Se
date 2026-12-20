"""Local speech-to-text with faster-whisper (no AWS, no API key). Returns word timestamps."""
import os

_model = None

# Nudges Whisper to write Hinglish in Roman letters (easier to read and to keyword-match)
HINGLISH_PROMPT = ("Aaj hum gajar ka halwa banayenge. Thoda sa ghee daalo, itna bas, "
                   "aise bhoonte raho jab tak rang badal jaye. Chutki bhar namak, doodh, chini.")


def transcribe_local(path, language="hi-IN"):
    """-> (full_text, [{"t": seconds, "w": word}])"""
    global _model
    from faster_whisper import WhisperModel  # lazy: slow import, big model download on first use
    if _model is None:
        # "small" is a good laptop default. Use WHISPER_MODEL=medium for better Hindi (slower).
        _model = WhisperModel(os.getenv("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")

    lang = {"hi-IN": "hi", "en-IN": "en"}.get(language)  # None -> auto-detect (e.g. Odia)
    segments, _info = _model.transcribe(
        path, language=lang, word_timestamps=True, vad_filter=True,
        initial_prompt=HINGLISH_PROMPT if lang == "hi" else None)

    texts, words = [], []
    for seg in segments:
        texts.append(seg.text.strip())
        for w in (seg.words or []):
            token = w.word.strip()
            if token:
                words.append({"t": float(w.start), "w": token})
    return " ".join(texts), words
