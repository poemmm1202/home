"""Extract frames and a Traditional-Chinese transcript from a recipe video.

Usage: python3 -I scripts/video2recipe.py <video_path> <out_dir> [frame_interval_sec]
"""
import os
import subprocess
import sys

import numpy as np
from faster_whisper import WhisperModel
from opencc import OpenCC

video, out_dir = sys.argv[1], sys.argv[2]
interval = float(sys.argv[3]) if len(sys.argv) > 3 else 1.5
os.makedirs(out_dir, exist_ok=True)
frames_dir = os.path.join(out_dir, "frames")
os.makedirs(frames_dir, exist_ok=True)

# Frames: one every `interval` seconds, scaled down for reading on-screen text.
subprocess.run(
    ["ffmpeg", "-loglevel", "error", "-y", "-i", video,
     "-vf", f"fps=1/{interval},scale=720:-2", os.path.join(frames_dir, "f_%03d.jpg")],
    check=True,
)

# Audio track -> transcript (skip if the video has no audio).
has_audio = subprocess.run(
    ["ffprobe", "-loglevel", "error", "-select_streams", "a", "-show_entries",
     "stream=index", "-of", "csv=p=0", video],
    capture_output=True, text=True,
).stdout.strip()

lines = []
if has_audio:
    # Decode with ffmpeg straight to float32 PCM (avoids PyAV version issues).
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", video,
                          "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    model = WhisperModel("medium", device="cpu", compute_type="int8",
                         download_root=os.path.expanduser("~/whisper-models"))
    segments, info = model.transcribe(
        audio, language="zh", vad_filter=True,
        initial_prompt="以下是繁體中文的料理教學影片。",
    )
    cc = OpenCC("s2twp")
    for s in segments:
        lines.append(f"[{s.start:6.1f}s] {cc.convert(s.text.strip())}")

transcript = os.path.join(out_dir, "transcript.txt")
with open(transcript, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) if lines else "(影片沒有聲音或沒辨識到語音)")

print(f"frames: {len(os.listdir(frames_dir))} in {frames_dir}")
print(f"transcript: {transcript}")
print("\n".join(lines))
