import subprocess
import json
import os
from typing import Optional
from engine.scanner import VideoFile


def extract_metadata(vf: VideoFile) -> VideoFile:
    """Extract metadata from a video file using ffprobe.

    Falls back to basic file-stat info if ffprobe is unavailable.
    """
    if not os.path.exists(vf.path):
        vf.error = "File not found"
        return vf

    try:
        info = _ffprobe(vf.path)
        if info:
            vf.duration_sec = info.get("duration", 0)
            vf.width = info.get("width", 0)
            vf.height = info.get("height", 0)
            vf.fps = info.get("fps", 0)
            vf.codec = info.get("codec", "")
            vf.bitrate_kbps = info.get("bitrate", 0) / 1000
            vf.has_audio = info.get("has_audio", False)
    except Exception as e:
        vf.error = f"Metadata extraction failed: {e}"

    return vf


def _ffprobe(filepath: str) -> Optional[dict]:
    """Run ffprobe and return parsed metadata."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet", "-print_format", "json",
                "-show_format", "-show_streams", filepath,
            ],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            return None
        data = json.loads(result.stdout)
    except (subprocess.TimeoutExpired, json.JSONDecodeError, FileNotFoundError):
        return None

    info = {"has_audio": False}
    video_stream = None
    audio_stream = None

    for stream in data.get("streams", []):
        codec_type = stream.get("codec_type")
        if codec_type == "video" and video_stream is None:
            video_stream = stream
        elif codec_type == "audio" and audio_stream is None:
            audio_stream = stream

    fmt = data.get("format", {})

    # Duration
    raw_dur = video_stream.get("duration") if video_stream else fmt.get("duration")
    if raw_dur:
        try:
            info["duration"] = round(float(raw_dur), 2)
        except (ValueError, TypeError):
            info["duration"] = 0

    # Dimensions
    if video_stream:
        info["width"] = video_stream.get("width", 0)
        info["height"] = video_stream.get("height", 0)

        # FPS
        fps_str = video_stream.get("r_frame_rate", "")
        if fps_str and "/" in fps_str:
            try:
                num, den = fps_str.split("/")
                info["fps"] = round(float(num) / float(den), 2)
            except (ValueError, ZeroDivisionError):
                info["fps"] = 0
        else:
            try:
                info["fps"] = round(float(fps_str), 2)
            except (ValueError, TypeError):
                info["fps"] = 0

        # Codec
        info["codec"] = video_stream.get("codec_name", "")

    # Overall bitrate
    raw_br = fmt.get("bit_rate")
    if raw_br:
        try:
            info["bitrate"] = float(raw_br)
        except (ValueError, TypeError):
            info["bitrate"] = 0
    else:
        info["bitrate"] = 0

    if audio_stream:
        info["has_audio"] = True

    return info


def video_resolution_label(width: int, height: int) -> str:
    """Return a human-readable resolution label."""
    if width >= 3840 or height >= 2160:
        return "4K"
    elif width >= 2560 or height >= 1440:
        return "2K"
    elif width >= 1920 or height >= 1080:
        return "1080p"
    elif width >= 1280 or height >= 720:
        return "720p"
    elif width >= 640 or height >= 480:
        return "480p"
    return "低分辨率"


def video_duration_label(seconds: float) -> str:
    """Return a human-readable duration label."""
    if seconds <= 60:
        return "短视频 (< 1分钟)"
    elif seconds <= 600:
        return "中视频 (1-10分钟)"
    elif seconds <= 3600:
        return "长视频 (10-60分钟)"
    return "超长视频 (> 1小时)"
