"""
Preset organization templates.
"""

from typing import List

from engine.scanner import VideoFile
from engine.metadata import video_resolution_label, video_duration_label
from organizer.actions import ActionLogger


def organize_by_category(videos: List[VideoFile], base_dir: str,
                          logger: ActionLogger, dry_run: bool = True):
    """Organize videos into subdirectories by AI-detected category."""
    for vf in videos:
        cat = vf.category or "未分类"
        # Sanitize category name for filesystem
        safe_cat = cat.replace("/", "-").replace("\\", "-").strip()
        dest_dir = f"{base_dir}/分类/{safe_cat}"
        dest_path = f"{dest_dir}/{vf.name}"
        if dest_path != vf.path:
            logger.plan("move", vf.path, dest_path)


def organize_by_resolution(videos: List[VideoFile], base_dir: str,
                            logger: ActionLogger, dry_run: bool = True):
    """Organize videos by resolution (4K, 1080p, etc.)."""
    for vf in videos:
        label = video_resolution_label(vf.width, vf.height)
        dest_dir = f"{base_dir}/分辨率/{label}"
        dest_path = f"{dest_dir}/{vf.name}"
        if dest_path != vf.path:
            logger.plan("move", vf.path, dest_path)


def organize_by_duration(videos: List[VideoFile], base_dir: str,
                          logger: ActionLogger, dry_run: bool = True):
    """Organize videos by duration category."""
    for vf in videos:
        label = video_duration_label(vf.duration_sec)
        # Simplify label for folder name
        if "短" in label:
            folder = "短视频"
        elif "中" in label:
            folder = "中视频"
        elif "长" in label:
            folder = "长视频"
        else:
            folder = "超长视频"
        dest_dir = f"{base_dir}/时长/{folder}"
        dest_path = f"{dest_dir}/{vf.name}"
        if dest_path != vf.path:
            logger.plan("move", vf.path, dest_path)


def organize_remove_duplicates(videos: List[VideoFile], base_dir: str,
                                logger: ActionLogger, dry_run: bool = True):
    """Move identified duplicate videos to a _duplicates folder."""
    dup_dir = f"{base_dir}/_重复文件"
    for vf in videos:
        if getattr(vf, "is_duplicate", False):
            dest_path = f"{dup_dir}/{vf.name}"
            logger.plan("move", vf.path, dest_path)


TEMPLATES = {
    "category": {
        "name": "按场景分类",
        "description": "根据 AI 识别的场景类别（风景、人物、运动等）分类",
        "func": organize_by_category,
    },
    "resolution": {
        "name": "按分辨率分类",
        "description": "根据视频分辨率（4K、1080p、720p 等）分类",
        "func": organize_by_resolution,
    },
    "duration": {
        "name": "按时长分类",
        "description": "根据视频时长（短视频、中视频、长视频）分类",
        "func": organize_by_duration,
    },
    "dedup": {
        "name": "移除重复文件",
        "description": "将检测到的重复/相似视频移至 _重复文件 文件夹",
        "func": organize_remove_duplicates,
    },
}
