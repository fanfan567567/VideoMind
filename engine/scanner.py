import os
import hashlib
from dataclasses import dataclass, field
from typing import List, Optional

VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv",
    ".webm", ".ts", ".m4v", ".3gp", ".mpg", ".mpeg",
    ".rmvb", ".asf", ".f4v", ".vob", ".divx"
}


@dataclass
class VideoFile:
    path: str
    name: str
    ext: str
    size_bytes: int
    fingerprint: str = ""

    # metadata (populated by engine.metadata)
    duration_sec: float = 0
    width: int = 0
    height: int = 0
    fps: float = 0
    codec: str = ""
    bitrate_kbps: float = 0
    has_audio: bool = False

    # analysis results (populated by engine.analyzer)
    category: str = ""
    category_confidence: float = 0
    objects: list = field(default_factory=list)
    tags: list = field(default_factory=list)

    # analysis state
    analyzed: bool = False
    error: str = ""


def scan_directory(root_path: str) -> List[VideoFile]:
    """Recursively scan a directory for video files."""
    videos = []
    for dirpath, _, filenames in os.walk(root_path):
        for fname in filenames:
            ext = os.path.splitext(fname)[1].lower()
            if ext in VIDEO_EXTENSIONS:
                full_path = os.path.join(dirpath, fname)
                try:
                    stat = os.stat(full_path)
                except OSError:
                    continue
                vf = VideoFile(
                    path=full_path,
                    name=fname,
                    ext=ext,
                    size_bytes=stat.st_size,
                    fingerprint=_quick_fingerprint(full_path),
                )
                videos.append(vf)
    return videos


def scan_multiple(directories: List[str]) -> List[VideoFile]:
    """Scan multiple directories, deduplicating by path."""
    seen = set()
    result = []
    for d in directories:
        if not os.path.isdir(d):
            continue
        for vf in scan_directory(d):
            if vf.path not in seen:
                seen.add(vf.path)
                result.append(vf)
    return result


def _quick_fingerprint(filepath: str, chunk_size: int = 8192) -> str:
    """Fast partial hash for initial file identity check."""
    h = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            head = f.read(chunk_size)
            if os.path.getsize(filepath) > chunk_size * 2:
                f.seek(-chunk_size, os.SEEK_END)
                tail = f.read(chunk_size)
            else:
                tail = b""
            h.update(head)
            h.update(tail)
    except OSError:
        return ""
    return h.hexdigest()
