"""
Comprehensive video analysis engine.

Ties together: frame extraction → scene classification → object detection → metadata.
"""

from typing import List, Dict, Tuple
import os
import json
from PIL import Image

from engine.scanner import VideoFile
from engine.metadata import extract_metadata, video_resolution_label, video_duration_label


class VideoAnalyzer:
    """Orchestrates full analysis of a video file."""

    def __init__(self, frame_interval: int = 5, max_frames: int = 20,
                 confidence_threshold: float = 0.3):
        self.frame_interval = frame_interval
        self.max_frames = max_frames
        self.confidence_threshold = confidence_threshold

        self._classifier = None
        self._detector = None

    @property
    def classifier(self):
        if self._classifier is None:
            from engine.classifier import SceneClassifier
            self._classifier = SceneClassifier()
        return self._classifier

    @property
    def detector(self):
        if self._detector is None:
            from engine.detector import ObjectDetector
            self._detector = ObjectDetector()
        return self._detector

    def analyze(self, vf: VideoFile) -> VideoFile:
        """Run full analysis pipeline on a single VideoFile. Returns the updated object."""
        try:
            # Step 1: Metadata
            vf = extract_metadata(vf)

            # Step 2: Extract key frames
            frames = self._extract_frames(vf.path)
            if not frames:
                vf.error = "No frames could be extracted"
                vf.analyzed = True
                return vf

            # Step 3: Scene classification
            cat, conf, votes = self.classifier.classify_frames(frames)
            if conf >= self.confidence_threshold:
                vf.category = cat
                vf.category_confidence = round(conf, 3)

            # Step 4: Object detection
            objects = self.detector.detect_aggregate(frames)
            vf.objects = objects
            # Add top objects as tags
            vf.tags = [o["label"] for o in objects[:10]]

            vf.analyzed = True
        except Exception as e:
            vf.error = f"Analysis failed: {e}"
            vf.analyzed = True

        return vf

    def analyze_batch(self, videos: List[VideoFile],
                      progress_callback=None) -> List[VideoFile]:
        """Analyze a batch of videos with optional progress callback."""
        total = len(videos)
        for i, vf in enumerate(videos):
            if vf.analyzed:
                if progress_callback:
                    progress_callback(i + 1, total, vf)
                continue
            self.analyze(vf)
            if progress_callback:
                progress_callback(i + 1, total, vf)
        return videos

    def _extract_frames(self, video_path: str) -> List[Image.Image]:
        """Extract key frames from a video file using OpenCV."""
        import cv2
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return []

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        if fps <= 0:
            cap.release()
            return []

        duration = total_frames / fps
        frame_step = max(1, int(fps * self.frame_interval))
        max_samples = self.max_frames

        frames = []
        frame_idx = 0
        while frame_idx < total_frames and len(frames) < max_samples:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            if ret and frame is not None:
                # BGR → RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(frame_rgb)
                frames.append(pil_img)
            frame_idx += frame_step

        cap.release()
        return frames
