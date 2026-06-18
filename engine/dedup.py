"""
Video deduplication via perceptual hashing.

Extracts frames from each video, computes pHash, and groups similar videos.
"""

from typing import List, Dict, Tuple
import os
from collections import defaultdict
from engine.scanner import VideoFile


def _phash_frame(image, hash_size: int = 16) -> str:
    """Compute perceptual hash for a PIL Image."""
    import imagehash
    return str(imagehash.phash(image, hash_size=hash_size))


def _hamming_dist(h1: str, h2: str) -> int:
    """Compute Hamming distance between two hex hash strings."""
    try:
        b1 = int(h1, 16)
        b2 = int(h2, 16)
        return (b1 ^ b2).bit_count()
    except ValueError:
        return 999


def compute_video_hash(vf: VideoFile, max_frames: int = 3) -> str:
    """Compute a composite pHash for a video file.

    Samples the first few frames and returns a concatenated hash string.
    """
    import cv2
    from PIL import Image

    cap = cv2.VideoCapture(vf.path)
    if not cap.isOpened():
        return ""

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0 or total_frames <= 0:
        cap.release()
        return ""

    hashes = []
    positions = [0]
    if total_frames > 1:
        positions.append(total_frames // 2)
    if total_frames > 2:
        positions.append(total_frames - 1)

    for pos in positions[:max_frames]:
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
        ret, frame = cap.read()
        if ret and frame is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h = _phash_frame(Image.fromarray(rgb))
            hashes.append(h)

    cap.release()
    return "|".join(hashes) if hashes else ""


def find_duplicates(videos: List[VideoFile], threshold: int = 8) -> List[List[VideoFile]]:
    """Group videos into duplicate/similar clusters.

    Each element of the returned list is a group of 2+ videos that are
    similar to each other.
    """
    # Compute hashes for all videos
    for vf in videos:
        if not vf.fingerprint:
            continue
        vf._phash = compute_video_hash(vf)

    # Sort by size for efficiency: exact size matches first
    by_size = defaultdict(list)
    for vf in videos:
        by_size[vf.size_bytes].append(vf)

    groups = []
    visited = set()

    for vf in videos:
        if vf.path in visited:
            continue
        if not hasattr(vf, "_phash") or not vf._phash:
            continue

        cluster = [vf]
        visited.add(vf.path)

        # Only compare with videos of similar size (±10%)
        for other in videos:
            if other.path in visited:
                continue
            if not hasattr(other, "_phash") or not other._phash:
                continue

            size_diff = abs(vf.size_bytes - other.size_bytes) / max(vf.size_bytes, 1)
            if size_diff > 0.1:
                continue

            dist = _hamming_dist(vf._phash, other._phash)
            if dist <= threshold:
                cluster.append(other)
                visited.add(other.path)

        if len(cluster) >= 2:
            groups.append(cluster)

    return groups


def mark_duplicates(videos: List[VideoFile]) -> List[VideoFile]:
    """Find duplicates and tag them for later organization.

    Adds a `is_duplicate` attribute and `duplicate_of` attribute to VideoFiles.
    """
    groups = find_duplicates(videos)
    for group in groups:
        # Keep the highest-resolution video as the "original"
        best = max(group, key=lambda v: v.width * v.height)
        for vf in group:
            vf.is_duplicate = True
            vf.duplicate_of = best.path
        best.is_duplicate = False
        best.duplicate_of = None
    return videos
