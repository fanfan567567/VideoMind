"""
Background worker threads for CPU-intensive operations.

Keeps the GUI responsive by running video analysis and file operations
on separate QThreads.
"""

from typing import List, Dict

from PySide6.QtCore import QThread, Signal

from engine.scanner import VideoFile, scan_multiple
from engine.analyzer import VideoAnalyzer
from engine.dedup import mark_duplicates
from organizer.rule_engine import RuleEngine


class ScanWorker(QThread):
    """Scans directories for video files in background."""
    progress = Signal(int, str)  # current count, status message
    finished = Signal(list)  # list of VideoFile
    error = Signal(str)

    def __init__(self, directories: List[str], parent=None):
        super().__init__(parent)
        self.directories = directories

    def run(self):
        try:
            self.progress.emit(0, "正在扫描文件夹...")
            videos = scan_multiple(self.directories)
            self.progress.emit(len(videos), f"扫描完成，找到 {len(videos)} 个视频文件")
            self.finished.emit(videos)
        except Exception as e:
            self.error.emit(str(e))


class AnalyzeWorker(QThread):
    """Analyzes videos (metadata + AI classification + detection) in background."""
    progress = Signal(int, int, object)  # current, total, VideoFile
    video_done = Signal(object)  # VideoFile (one per video)
    all_done = Signal(list)  # list of VideoFile
    error = Signal(str)

    def __init__(self, videos: List[VideoFile], config: dict, parent=None):
        super().__init__(parent)
        self.videos = videos
        self.config = config
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            analyzer = VideoAnalyzer(
                frame_interval=self.config.get("frame_interval_sec", 5),
                max_frames=self.config.get("max_frames_per_video", 20),
                confidence_threshold=self.config.get("confidence_threshold", 0.3),
            )

            total = len(self.videos)
            for i, vf in enumerate(self.videos):
                if self._cancel:
                    break
                if vf.analyzed:
                    self.progress.emit(i + 1, total, vf)
                    self.video_done.emit(vf)
                    continue

                analyzer.analyze(vf)
                self.progress.emit(i + 1, total, vf)
                self.video_done.emit(vf)

            self.all_done.emit(self.videos)
        except Exception as e:
            self.error.emit(str(e))


class DedupWorker(QThread):
    """Finds duplicate videos in background."""
    progress = Signal(str)
    finished = Signal(list, list)  # all videos, duplicate groups
    error = Signal(str)

    def __init__(self, videos: List[VideoFile], parent=None):
        super().__init__(parent)
        self.videos = videos

    def run(self):
        try:
            self.progress.emit("正在计算视频指纹...")
            mark_duplicates(self.videos)
            from engine.dedup import find_duplicates
            self.progress.emit("正在比对相似度...")
            groups = find_duplicates(self.videos)
            self.progress.emit(f"去重完成，发现 {len(groups)} 组相似视频")
            self.finished.emit(self.videos, groups)
        except Exception as e:
            self.error.emit(str(e))


class OrganizeWorker(QThread):
    """Applies organization rules in background."""
    progress = Signal(str)
    finished = Signal(object)  # ActionLogger
    error = Signal(str)

    def __init__(self, videos: List[VideoFile], base_dir: str,
                 rules: List[str], dry_run: bool = True, parent=None):
        super().__init__(parent)
        self.videos = videos
        self.base_dir = base_dir
        self.rules = rules
        self.dry_run = dry_run

    def run(self):
        try:
            engine = RuleEngine(self.base_dir)
            self.progress.emit("正在规划整理方案...")
            logger = engine.apply(self.videos, self.rules, dry_run=self.dry_run)

            if not self.dry_run:
                self.progress.emit("正在执行整理操作...")
                ok, fail = engine.execute()
                self.progress.emit(f"整理完成：成功 {ok} 项，失败 {fail} 项")
            else:
                actions = len(logger.actions)
                self.progress.emit(f"预览模式：共 {actions} 项待整理")

            self.finished.emit(logger)
        except Exception as e:
            self.error.emit(str(e))
