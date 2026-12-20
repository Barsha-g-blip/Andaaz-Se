
import whisper
import os

_model = None

def transcribe_audio(audio_path, language=None):
    global _model

    if _model is None:
        model_name = os.getenv("WHISPER_MODEL", "base")
        print(f"Loading Whisper model: {model_name}")
        _model = whisper.load_model(model_name)

    result = _model.transcribe(
        audio_path,
        language=language,
        initial_prompt=None,
        fp16=False
    )

    return result["text"].strip()
