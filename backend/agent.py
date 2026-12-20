"""Strands agent: transcript (timestamped) + video frames -> structured recipe JSON."""
import json
import os
import subprocess

from strands import Agent, tool

PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()   # ollama | gemini | bedrock
REGION = os.getenv("AWS_REGION", "us-east-1")
MODEL_ID = os.getenv("LLM_MODEL") or os.getenv("BEDROCK_MODEL_ID", "")
MAX_LOOKS = int(os.getenv("MAX_LOOKS", "12" if PROVIDER == "bedrock" else "6"))


def make_model():
    """Pick the LLM. Default = Ollama running on this laptop: no account, no keys."""
    if PROVIDER == "ollama":
        from strands.models.ollama import OllamaModel
        return OllamaModel(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
                           model_id=MODEL_ID or "gemma3:4b")  # gemma3 can read images
    if PROVIDER == "gemini":  # free key from aistudio.google.com, set GEMINI_API_KEY
        from strands.models.gemini import GeminiModel
        return GeminiModel(client_args={"api_key": os.environ["GEMINI_API_KEY"]},
                           model_id=MODEL_ID or "gemini-2.0-flash", params={"max_output_tokens": 4000})
    if PROVIDER == "bedrock":
        from strands.models import BedrockModel
        return BedrockModel(model_id=MODEL_ID, region_name=REGION, max_tokens=4000)
    raise ValueError(f"Unknown LLM_PROVIDER: {PROVIDER}")

# Hints only. Transcribe's hi-IN output is Devanagari, so we include both scripts.
VAGUE_HINTS = [
    "thoda", "thodi", "itna", "itni", "itne", "aise", "yahan tak", "bas", "jab tak",
    "chutki", "mutthi", "handful", "little", "this much", "like this",
    "थोड़ा", "थोड़ी", "इतना", "इतनी", "इतने", "ऐसे", "यहाँ तक", "यहां तक", "बस",
    "जब तक", "चुटकी", "मुट्ठी",
]

SYSTEM = """You turn a grandmother's (dadi's) Hinglish cooking commentary into a recipe
a first-timer can follow. You get a timestamped transcript like "[12.4s] thoda sa ghee daalo".
The transcript may be in Devanagari or Roman script, and may contain recognition errors.

Process:
1. Call find_vague_moments, and also scan the transcript yourself for vague quantities
   ("thoda sa", "itna", "aise", "jab tak ye ho jaye", pinch/handful gestures) and visual cues.
2. If look_around is available, call it at each such moment (it returns 3 frames around the
   timestamp: her hand gesture is often 1-2 seconds off from the word). Use get_transcript_window
   (+-5s) for context. Look at hands, pan, and food.
3. Convert vague amounts to concrete ones (e.g. "thoda sa elaichi" -> "1/4 tsp") with a
   confidence: high / medium / low. NEVER invent silently. If you could not see it, say low.
4. Preserve sensory cues exactly: colour, texture, smell, sound, consistency. Example:
   cue = "carrots turn deep red and glossy, shrink, raw smell gone; ghee separating at edges".
5. Write in simple English a first-timer follows; keep Hindi words in brackets, e.g. khoya (milk solids).

Return ONLY JSON, no markdown fences, with exactly this shape:
{"name": str, "description": str (1-2 warm sentences), "region": str, "category": str,
 "time": str like "45 min", "level": "Easy"|"Medium"|"Hard", "emoji": str, "serves": str,
 "ingredients": [{"item": str, "amount": str, "note": str, "confidence": "high"|"medium"|"low"}],
 "steps": [{"instruction": str, "cue": str, "timestamp_sec": number, "time_estimate": str,
            "confidence": "high"|"medium"|"low"}],
 "dadi_tips": [str],
 "uncertain": [str]   // things a human should verify, in plain language
}
Use "" for cue when there is none. timestamp_sec = when she does/says this step."""


def make_segments(words, gap=0.9, max_words=14):
    segs, cur = [], []
    for w in words:
        if cur and (w["t"] - cur[-1]["t"] > gap or len(cur) >= max_words):
            segs.append(cur)
            cur = []
        cur.append(w)
    if cur:
        segs.append(cur)
    return [f"[{s[0]['t']:.1f}s] " + " ".join(x["w"] for x in s) for s in segs]


def grab_frame(video_path, t):
    """One JPEG frame (768px wide) at time t, as bytes. None on failure."""
    p = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", video_path, "-frames:v", "1",
         "-vf", "scale=768:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
        capture_output=True)
    return p.stdout if p.returncode == 0 and p.stdout else None


def parse_json(text):
    text = text.strip()
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b == -1:
        raise ValueError("Agent did not return JSON: " + text[:200])
    return json.loads(text[a:b + 1])


def build_recipe_with_tools(words, video_path=None):
    """Tool-calling agent that views frames itself (needs a model whose tool results can carry images, e.g. Bedrock Claude).
    words: [{"t": seconds, "w": token}]. video_path: mp4 or None (audio-only)."""
    looks = {"n": 0}

    @tool
    def get_transcript_window(start_sec: float, end_sec: float) -> str:
        """Return what dadi said between start_sec and end_sec."""
        return " ".join(x["w"] for x in words if start_sec <= x["t"] <= end_sec)

    @tool
    def find_vague_moments() -> str:
        """List timestamps where dadi used vague quantities or visual cues."""
        hits = [{"time": x["t"], "word": x["w"]} for x in words
                if x["w"].strip(".,?!").lower() in VAGUE_HINTS]
        return json.dumps(hits, ensure_ascii=False)

    @tool
    def look_around(timestamp_sec: float) -> dict:
        """Look at 3 video frames (1.5s before, at, 1.5s after) around this time to see
        her hands, the pan and the food. Use for any vague quantity or visual cue."""
        if looks["n"] >= MAX_LOOKS:
            return {"status": "error", "content": [{"text":
                    "Frame budget used up. Mark remaining quantities as low confidence."}]}
        looks["n"] += 1
        blocks = []
        for off in (-1.5, 0.0, 1.5):
            t = max(0.0, timestamp_sec + off)
            data = grab_frame(video_path, t)
            if data:
                blocks.append({"text": f"frame at {t:.1f}s"})
                blocks.append({"image": {"format": "jpeg", "source": {"bytes": data}}})
        if not blocks:
            return {"status": "error", "content": [{"text": "No frame available here."}]}
        return {"status": "success", "content": blocks}

    tools = [get_transcript_window, find_vague_moments]
    if video_path:
        tools.append(look_around)

    model = make_model()
    agent = Agent(model=model, tools=tools, system_prompt=SYSTEM)

    lines = "\n".join(make_segments(words))
    note = ("A video IS available: use look_around." if video_path else
            "NO video available (audio only): you cannot see gestures. Give best-guess "
            "amounts with confidence 'low' and list them under 'uncertain'.")
    result = agent(f"{note}\n\nTRANSCRIPT:\n{lines}\n\nBuild the recipe JSON now.")
    return parse_json(str(result))


# ---------------------------------------------------------------------------
# Two-stage agents for models without image-in-tool-result support (Ollama, Gemini).
# Stage 1: for each vague moment, a "looker" agent gets 3 frames + the sentence and describes what it sees.
# Stage 2: the "writer" agent builds the recipe from the transcript + those visual notes.
# ---------------------------------------------------------------------------
LOOKER_SYSTEM = """You look at 3 cooking-video frames (1.5s before, at, 1.5s after a moment) plus what the
cook said. Answer in 2-3 short lines: (1) what her hand/spoon/pan/food shows about the AMOUNT or STATE
(e.g. 'pinch between two fingers', 'heaped tablespoon', 'carrots deep red and shrunken'),
(2) your best concrete estimate (e.g. '~1 tbsp'), (3) confidence: high/medium/low.
If you cannot see hands or food clearly, say so and give confidence low. Never invent details."""

WRITER_SYSTEM = SYSTEM.replace(
    "1. Call find_vague_moments, and also scan the transcript yourself for vague quantities\n"
    "   (\"thoda sa\", \"itna\", \"aise\", \"jab tak ye ho jaye\", pinch/handful gestures) and visual cues.\n"
    "2. If look_around is available, call it at each such moment (it returns 3 frames around the\n"
    "   timestamp: her hand gesture is often 1-2 seconds off from the word). Use get_transcript_window\n"
    "   (+-5s) for context. Look at hands, pan, and food.\n",
    "1. Scan the transcript for vague quantities (\"thoda sa\", \"itna\", \"aise\", \"jab tak ye ho jaye\") and visual cues.\n"
    "2. VISUAL NOTES (if given) describe what the camera saw at those moments. Use them for amounts and cues.\n")


def pick_moments(words, min_gap=4.0):
    """Timestamps of vague phrases, at least min_gap seconds apart, capped at MAX_LOOKS."""
    picked = []
    for x in words:
        if x["w"].strip(".,?!।").lower() in VAGUE_HINTS:
            if not picked or x["t"] - picked[-1] >= min_gap:
                picked.append(x["t"])
    return picked[:MAX_LOOKS]


def describe_moment(model, words, video_path, t):
    blocks, got = [], 0
    said = " ".join(w["w"] for w in words if t - 5 <= w["t"] <= t + 5)
    blocks.append({"text": f'The cook said around {t:.1f}s: "{said}". Frames follow.'})
    for off in (-1.5, 0.0, 1.5):
        data = grab_frame(video_path, max(0.0, t + off))
        if data:
            got += 1
            blocks.append({"image": {"format": "jpeg", "source": {"bytes": data}}})
    if not got:
        return f"[{t:.1f}s] could not extract frames. Confidence: low."
    try:
        looker = Agent(model=model, system_prompt=LOOKER_SYSTEM, callback_handler=None)
        return f"[{t:.1f}s] said: \"{said}\"\n  saw: {str(looker(blocks)).strip()}"
    except Exception as e:  # a failed look must not kill the whole recipe
        print("look failed:", repr(e))
        return f"[{t:.1f}s] could not analyse frames ({type(e).__name__}). Confidence: low."


REQUIRED = {"name": "Untitled recipe", "description": "", "region": "Family recipe", "category": "Dadi ka khana",
            "time": "-", "level": "Easy", "emoji": "🍲", "serves": ""}


def normalize(r):
    """Small local models drift from the schema; make sure the frontend never crashes."""
    for k, v in REQUIRED.items():
        r.setdefault(k, v)
    for k in ("ingredients", "steps", "dadi_tips", "uncertain"):
        if not isinstance(r.get(k), list):
            r[k] = []
    r["ingredients"] = [i if isinstance(i, dict) else {"item": str(i), "amount": "", "note": "", "confidence": "low"}
                        for i in r["ingredients"]]
    r["steps"] = [s if isinstance(s, dict) else {"instruction": str(s), "cue": "", "confidence": "low"}
                  for s in r["steps"]]
    return r


def build_recipe_two_stage(words, video_path=None):
    model = make_model()
    notes = []
    if video_path:
        notes = [describe_moment(model, words, video_path, t) for t in pick_moments(words)]
    note = ("VISUAL NOTES (what the camera saw):\n" + "\n".join(notes) if notes else
            "NO video available (audio only): you cannot see gestures. Give best-guess "
            "amounts with confidence 'low' and list them under 'uncertain'.")
    prompt = f"{note}\n\nTRANSCRIPT:\n" + "\n".join(make_segments(words)) + "\n\nBuild the recipe JSON now."
    writer = Agent(model=model, system_prompt=WRITER_SYSTEM, callback_handler=None)
    out = str(writer(prompt))
    try:
        return normalize(parse_json(out))
    except (ValueError, json.JSONDecodeError):  # one repair attempt
        fixed = str(writer("That was not valid JSON. Return ONLY the recipe as valid JSON in the required shape, nothing else."))
        return normalize(parse_json(fixed))


def build_recipe(words, video_path=None):
    if PROVIDER == "bedrock":
        return normalize(build_recipe_with_tools(words, video_path))
    return build_recipe_two_stage(words, video_path)


if __name__ == "__main__":  # offline test: python agent.py video.mp4 words.json
    import sys
    vid = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None
    w = json.load(open(sys.argv[2], encoding="utf-8"))
    print(json.dumps(build_recipe(w, vid), indent=2, ensure_ascii=False))
