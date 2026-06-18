"""
Center + Right panel: video list with thumbnails and detail view.
"""

from typing import List, Dict, Tuple
import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QLabel, QTextEdit, QSplitter, QHeaderView, QAbstractItemView,
    QGroupBox, QProgressBar,
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QPixmap, QIcon

from engine.scanner import VideoFile
from engine.metadata import video_resolution_label, video_duration_label


class ResultPanel(QWidget):
    """Shows analysis results: video table + detail panel."""

    video_selected = Signal(object)  # VideoFile

    def __init__(self, parent=None):
        super().__init__(parent)
        self.videos: List[VideoFile] = []
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Horizontal)

        # --- Video table ---
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(4, 4, 4, 4)

        table_label = QLabel("视频列表")
        table_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        left_layout.addWidget(table_label)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["文件名", "类别", "分辨率", "时长", "状态"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_selection)
        left_layout.addWidget(self.table)

        splitter.addWidget(left_widget)

        # --- Detail panel (right) ---
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(4, 4, 4, 4)

        detail_label = QLabel("详细信息")
        detail_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        right_layout.addWidget(detail_label)

        # Thumbnail placeholder
        self.thumbnail = QLabel()
        self.thumbnail.setFixedHeight(200)
        self.thumbnail.setAlignment(Qt.AlignCenter)
        self.thumbnail.setStyleSheet(
            "QLabel { background-color: #f0f0f0; border: 1px solid #ddd; border-radius: 4px; }"
        )
        self.thumbnail.setText("选择视频查看详情")
        right_layout.addWidget(self.thumbnail)

        # File info
        file_group = QGroupBox("文件信息")
        file_layout = QVBoxLayout(file_group)
        self.file_info = QLabel("")
        self.file_info.setWordWrap(True)
        file_layout.addWidget(self.file_info)
        right_layout.addWidget(file_group)

        # Category info
        cat_group = QGroupBox("AI 识别结果")
        cat_layout = QVBoxLayout(cat_group)
        self.category_info = QLabel("")
        self.category_info.setWordWrap(True)
        cat_layout.addWidget(self.category_info)
        right_layout.addWidget(cat_group)

        # Objects info
        obj_group = QGroupBox("检测到的物体")
        obj_layout = QVBoxLayout(obj_group)
        self.objects_info = QTextEdit()
        self.objects_info.setReadOnly(True)
        self.objects_info.setMaximumHeight(120)
        obj_layout.addWidget(self.objects_info)
        right_layout.addWidget(obj_group)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 1)

        layout.addWidget(splitter)

    def set_videos(self, videos: List[VideoFile]):
        self.videos = videos
        self._populate_table()

    def update_video(self, vf: VideoFile):
        """Update a single video row when analysis completes."""
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.data(Qt.UserRole) == vf.path:
                self._fill_row(row, vf)
                return

    def _populate_table(self):
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.videos))
        for row, vf in enumerate(self.videos):
            self._fill_row(row, vf)

    def _fill_row(self, row: int, vf: VideoFile):
        # Filename
        name_item = QTableWidgetItem(vf.name)
        name_item.setData(Qt.UserRole, vf.path)
        name_item.setToolTip(vf.path)
        self.table.setItem(row, 0, name_item)

        # Category
        cat = vf.category or ("分析中..." if not vf.analyzed else "未识别")
        self.table.setItem(row, 1, QTableWidgetItem(cat))

        # Resolution
        if vf.width and vf.height:
            res = f"{vf.width}x{vf.height} ({video_resolution_label(vf.width, vf.height)})"
        else:
            res = "-"
        self.table.setItem(row, 2, QTableWidgetItem(res))

        # Duration
        if vf.duration_sec:
            mins = int(vf.duration_sec // 60)
            secs = int(vf.duration_sec % 60)
            dur = f"{mins}:{secs:02d}"
        else:
            dur = "-"
        self.table.setItem(row, 3, QTableWidgetItem(dur))

        # Status
        if vf.error:
            status = f"错误: {vf.error[:30]}"
        elif vf.analyzed:
            status = "已完成"
        else:
            status = "待分析"
        self.table.setItem(row, 4, QTableWidgetItem(status))

    def _on_selection(self):
        rows = set()
        for idx in self.table.selectedIndexes():
            rows.add(idx.row())
        if len(rows) != 1:
            return
        row = rows.pop()
        vf = self.videos[row] if row < len(self.videos) else None
        if vf:
            self._show_detail(vf)
            self.video_selected.emit(vf)

    def _show_detail(self, vf: VideoFile):
        # Thumbnail: attempt to load first frame
        self.thumbnail.clear()
        thumb_path = self._get_thumbnail(vf)
        if thumb_path and os.path.exists(thumb_path):
            pix = QPixmap(thumb_path)
            if not pix.isNull():
                self.thumbnail.setPixmap(pix.scaled(
                    self.thumbnail.width(), self.thumbnail.height(),
                    Qt.KeepAspectRatio, Qt.SmoothTransformation,
                ))
                self.thumbnail.setText("")
                return
        self.thumbnail.setText("(无预览图)")

        # File info
        size_mb = vf.size_bytes / (1024 * 1024)
        info_lines = [
            f"文件名: {vf.name}",
            f"路径: {vf.path}",
            f"大小: {size_mb:.1f} MB",
        ]
        if vf.width and vf.height:
            info_lines.append(f"分辨率: {vf.width}x{vf.height} ({video_resolution_label(vf.width, vf.height)})")
        if vf.duration_sec:
            mins = int(vf.duration_sec // 60)
            secs = int(vf.duration_sec % 60)
            info_lines.append(f"时长: {mins}:{secs:02d}")
        if vf.fps:
            info_lines.append(f"帧率: {vf.fps:.1f} fps")
        if vf.codec:
            info_lines.append(f"编码: {vf.codec}")
        if vf.bitrate_kbps:
            info_lines.append(f"码率: {vf.bitrate_kbps:.0f} kbps")
        self.file_info.setText("\n".join(info_lines))

        # Category
        cat_lines = []
        if vf.category:
            cat_lines.append(f"场景类别: {vf.category} (置信度: {vf.category_confidence:.1%})")
        else:
            cat_lines.append("场景类别: 未识别")
        if vf.tags:
            cat_lines.append(f"标签: {', '.join(vf.tags[:10])}")
        self.category_info.setText("\n".join(cat_lines))

        # Objects
        if vf.objects:
            obj_lines = []
            for obj in vf.objects[:15]:
                obj_lines.append(f"• {obj['label']} (置信度: {obj['confidence']:.1%})")
            self.objects_info.setText("\n".join(obj_lines))
        else:
            self.objects_info.setText("(未检测到物体)")

    def _get_thumbnail(self, vf: VideoFile) -> str:
        """Try to extract a thumbnail from the video."""
        cache_dir = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "models", "thumbnails")
        os.makedirs(cache_dir, exist_ok=True)

        import hashlib
        thumb_name = hashlib.md5(vf.path.encode()).hexdigest() + ".jpg"
        thumb_path = os.path.join(cache_dir, thumb_name)

        if os.path.exists(thumb_path):
            return thumb_path

        try:
            import cv2
            cap = cv2.VideoCapture(vf.path)
            if cap.isOpened():
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                cap.set(cv2.CAP_PROP_POS_FRAMES, total // 3)
                ret, frame = cap.read()
                cap.release()
                if ret and frame is not None:
                    cv2.imwrite(thumb_path, frame, [cv2.IMWRITE_JPEG_QUALITY, 60])
                    return thumb_path
        except Exception:
            pass
        return ""

    def clear(self):
        self.videos = []
        self.table.setRowCount(0)
        self.thumbnail.clear()
        self.thumbnail.setText("选择视频查看详情")
        self.file_info.setText("")
        self.category_info.setText("")
        self.objects_info.setText("")
