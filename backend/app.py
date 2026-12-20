import json
import os
import shutil
import subprocess
import threading
import time
import uuid

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

load_dotenv()
from demo_data import RECIPE as DEMO_RECIPE, TRANSCRIPT as DEMO_TRANSCRIPT  # noqa: E402

# DEMO_MODE=1 -> no AWS, no ffmpeg: returns a canned sample recipe (clearly flagged to the UI)
DEMO = os.getenv("DEMO_MODE", "0") == "1"
# TRANSCRIBER=whisper (default, local, no AWS) or aws (Amazon Transcribe + S3)
TRANSCRIBER = os.getenv("TRANSCRIBER", "whisper").lower()
USE_AWS = (not DEMO) and TRANSCRIBER == "aws"
HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None

REGION = os.getenv("AWS_REGION", "us-east-1")
BUCKET = os.getenv("S3_BUCKET", "")
if USE_AWS and not BUCKET:
    raise SystemExit("TRANSCRIBER=aws needs S3_BUCKET in backend/.env. Or use TRANSCRIBER=whisper / DEMO_MODE=1.")
BASE = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE, "uploads")
CACHE_DIR = os.path.join(BASE, "cache")  # finished results, also your demo fallback
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(CACHE_DIR, exist_ok=True)

s3 = transcribe = None
if USE_AWS:
    import boto3
    s3 = boto3.client("s3", region_name=REGION)
    transcribe = boto3.client("transcribe", region_name=REGION)
JOBS = {}

app = Flask(__name__)
CORS(app)


@app.route("/")
def home():
    return jsonify({"message": "Welcome to Andaaz Se Backend!", "status": "running"})


@app.route("/api/health")
def health():
    return jsonify({"status": "success", "message": "Andaaz Se API is working!", "demo": DEMO, "transcriber": TRANSCRIBER, "ffmpeg": HAS_FFMPEG})


def has_video_stream(path):
    if not HAS_FFMPEG:
        return False
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=codec_type", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return "video" in p.stdout


def update(job_id, **kw):
    JOBS[job_id].update(kw)


def run_demo(job_id):
    try:
        time.sleep(2)
        update(job_id, status="transcribing")
        time.sleep(3)
        update(job_id, status="analysing", transcript=DEMO_TRANSCRIPT, has_video=True)
        time.sleep(4)
        update(job_id, status="done", recipe=DEMO_RECIPE)
    except Exception as e:
        update(job_id, status="error", error=str(e))


def transcribe_aws(job_id, mp4, language):
    s3.upload_file(mp4, BUCKET, f"uploads/{job_id}.mp4")

    update(job_id, status="transcribing")
    params = dict(
        TranscriptionJobName=job_id,
        Media={"MediaFileUri": f"s3://{BUCKET}/uploads/{job_id}.mp4"},
        MediaFormat="mp4",
        OutputBucketName=BUCKET,
        OutputKey=f"transcripts/{job_id}.json",
    )
    if language in ("hi-IN", "en-IN"):
        params["LanguageCode"] = language
    else:  # e.g. Odia: not offered by Transcribe -> let it pick between Hindi/English
        params["IdentifyLanguage"] = True
        params["LanguageOptions"] = ["hi-IN", "en-IN"]
    transcribe.start_transcription_job(**params)

    while True:
        job = transcribe.get_transcription_job(TranscriptionJobName=job_id)["TranscriptionJob"]
        if job["TranscriptionJobStatus"] in ("COMPLETED", "FAILED"):
            break
        time.sleep(3)
    if job["TranscriptionJobStatus"] == "FAILED":
        raise RuntimeError("Transcribe failed: " + job.get("FailureReason", "unknown"))

    raw = json.loads(s3.get_object(Bucket=BUCKET, Key=f"transcripts/{job_id}.json")["Body"].read())
    words = [{"t": float(i["start_time"]), "w": i["alternatives"][0]["content"]}
             for i in raw["results"]["items"] if i["type"] == "pronunciation"]
    text = raw["results"]["transcripts"][0]["transcript"]

    return text, words


def run_job(job_id, mp4, language):
    try:
        from agent import build_recipe  # imported here so DEMO_MODE needs no strands/AWS setup
        video = has_video_stream(mp4)
        if USE_AWS:
            text, words = transcribe_aws(job_id, mp4, language)
        else:
            update(job_id, status="transcribing")
            from transcribe_local import transcribe_local
            text, words = transcribe_local(mp4, language)
        if not words:
            raise RuntimeError("No speech detected in the recording. Please speak closer to the mic.")

        update(job_id, status="analysing", transcript=text, has_video=video)
        recipe = build_recipe(words, mp4 if video else None)

        update(job_id, status="done", recipe=recipe)
        final = JOBS[job_id]
        if USE_AWS:
            s3.put_object(Bucket=BUCKET, Key=f"results/{job_id}.json",
                          Body=json.dumps(final, ensure_ascii=False), ContentType="application/json")
        with open(os.path.join(CACHE_DIR, f"{job_id}.json"), "w", encoding="utf-8") as f:
            json.dump(final, f, ensure_ascii=False)
    except Exception as e:  # surface any failure to the UI
        print("Job error:", repr(e))
        update(job_id, status="error", error=str(e))


@app.route("/api/process", methods=["POST"])
def process():
    f = request.files.get("media")
    if not f:
        return jsonify({"error": "No media file received"}), 400

    job_id = uuid.uuid4().hex[:10]
    raw = os.path.join(UPLOAD_DIR, f"{job_id}_raw")
    mp4 = os.path.join(UPLOAD_DIR, f"{job_id}.mp4")
    f.save(raw)
    if DEMO:
        JOBS[job_id] = {"status": "uploading", "demo": True}
        threading.Thread(target=run_demo, args=(job_id,), daemon=True).start()
        return jsonify({"job_id": job_id})
    if HAS_FFMPEG:
        # Browser webm has no duration/seek index -> remux to mp4 so frame seeking works
        p = subprocess.run(["ffmpeg", "-y", "-i", raw, "-c:v", "libx264", "-preset", "veryfast",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", mp4], capture_output=True)
        if p.returncode != 0:
            return jsonify({"error": "ffmpeg failed: " + p.stderr.decode(errors="ignore")[-300:]}), 500
    else:  # no ffmpeg installed: still works, but audio only (cannot look at frames)
        print("WARNING: ffmpeg not found, running audio-only. Install ffmpeg to analyse video.")
        mp4 = raw

    JOBS[job_id] = {"status": "uploading"}
    lang = request.form.get("language", "hi-IN")
    threading.Thread(target=run_job, args=(job_id, mp4, lang), daemon=True).start()
    return jsonify({"job_id": job_id})
def run_transcript_job(job_id, transcript):
    try:
        from agent import build_recipe

        words = [
            {"t": i * 0.4, "w": word}
            for i, word in enumerate(transcript.split())
        ]

        if not words:
            raise RuntimeError("No speech detected.")

        recipe = build_recipe(words, None)

        update(
            job_id,
            status="done",
            transcript=transcript,
            recipe=recipe,
            demo=False
        )

    except Exception as e:
        print("Recipe error:", repr(e))
        update(job_id, status="error", error=str(e))


@app.route("/api/recipe-from-transcript", methods=["POST"])
def recipe_from_transcript():
    data = request.get_json(silent=True) or {}
    transcript = data.get("transcript", "").strip()

    if not transcript:
        return jsonify({"error": "Transcript is empty"}), 400

    job_id = uuid.uuid4().hex[:10]
    JOBS[job_id] = {"status": "analysing", "demo": False}

    threading.Thread(
        target=run_transcript_job,
        args=(job_id, transcript),
        daemon=True
    ).start()

    return jsonify({"job_id": job_id})

@app.route("/api/result/<job_id>")
def result(job_id):
    if job_id in JOBS:
        return jsonify(JOBS[job_id])
    path = os.path.join(CACHE_DIR, f"{job_id}.json")  # survives a server restart
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return jsonify(json.load(fh))
    return jsonify({"error": "Unknown job"}), 404


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False, port=5000, threaded=True)
