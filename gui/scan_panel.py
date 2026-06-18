"""
Left panel: directory tree and scan controls.
"""

from typing import List, Dict, Tuple
import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTreeWidget,
    QTreeWidgetItem, QLabel, QFileDialog, QGroupBox, QSpinBox,
    QFormLayout, QCheckBox, QHeaderView, QMessageBox,
)
from PySide6.QtCore import Signal, Qt


class ScanPanel(QWidget):
    """Panel for managing scan directories and settings."""

    scan_requested = Signal(list)  # directories
    analyze_requested = Signal()
    dedup_requested = Signal()
    organize_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.directories: List[str] = []
        self.video_count = 0
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # --- Directory section ---
        dir_label = QLabel("源文件夹")
        dir_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        layout.addWidget(dir_label)

        btn_row = QHBoxLayout()
        self.add_btn = QPushButton("+ 添加文件夹")
        self.add_btn.clicked.connect(self._add_directory)
        self.remove_btn = QPushButton("- 移除")
        self.remove_btn.clicked.connect(self._remove_directory)
        self.remove_btn.setEnabled(False)
        btn_row.addWidget(self.add_btn)
        btn_row.addWidget(self.remove_btn)
        layout.addLayout(btn_row)

        self.dir_tree = QTreeWidget()
        self.dir_tree.setHeaderLabels(["文件夹", "路径"])
        self.dir_tree.setAlternatingRowColors(True)
        self.dir_tree.setRootIsDecorated(True)
        self.dir_tree.header().setStretchLastSection(True)
        self.dir_tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.dir_tree.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.dir_tree, stretch=1)

        # --- Scan button ---
        self.scan_btn = QPushButton("开始扫描")
        self.scan_btn.setStyleSheet(
            "QPushButton { background-color: #0078d4; color: white; padding: 8px; "
            "border-radius: 4px; font-size: 14px; font-weight: bold; }"
            "QPushButton:hover { background-color: #106ebe; }"
            "QPushButton:disabled { background-color: #ccc; }"
        )
        self.scan_btn.clicked.connect(self._on_scan)
        self.scan_btn.setEnabled(False)
        layout.addWidget(self.scan_btn)

        # --- Settings group ---
        settings_group = QGroupBox("分析设置")
        settings_form = QFormLayout(settings_group)

        self.frame_interval = QSpinBox()
        self.frame_interval.setRange(1, 60)
        self.frame_interval.setValue(5)
        self.frame_interval.setSuffix(" 秒")
        settings_form.addRow("帧采样间隔:", self.frame_interval)

        self.max_frames = QSpinBox()
        self.max_frames.setRange(1, 100)
        self.max_frames.setValue(20)
        settings_form.addRow("每视频最大帧数:", self.max_frames)

        self.confidence = QSpinBox()
        self.confidence.setRange(1, 10)
        self.confidence.setValue(3)
        self.confidence.setPrefix("0.")
        self.confidence.setSuffix(" 阈值")
        settings_form.addRow("分类置信度:", self.confidence)

        self.enable_classify = QCheckBox("启用场景分类")
        self.enable_classify.setChecked(True)
        settings_form.addRow(self.enable_classify)

        self.enable_detect = QCheckBox("启用物体检测")
        self.enable_detect.setChecked(True)
        settings_form.addRow(self.enable_detect)

        layout.addWidget(settings_group)

        # --- Action buttons ---
        action_label = QLabel("操作")
        action_label.setStyleSheet("font-weight: bold; font-size: 13px; margin-top: 8px;")
        layout.addWidget(action_label)

        self.analyze_btn = QPushButton("AI 分析")
        self.analyze_btn.setEnabled(False)
        self.analyze_btn.clicked.connect(lambda: self.analyze_requested.emit())
        layout.addWidget(self.analyze_btn)

        self.dedup_btn = QPushButton("检测重复")
        self.dedup_btn.setEnabled(False)
        self.dedup_btn.clicked.connect(lambda: self.dedup_requested.emit())
        layout.addWidget(self.dedup_btn)

        self.organize_btn = QPushButton("整理文件")
        self.organize_btn.setEnabled(False)
        self.organize_btn.clicked.connect(lambda: self.organize_requested.emit())
        layout.addWidget(self.organize_btn)

    def _add_directory(self):
        path = QFileDialog.getExistingDirectory(self, "选择视频文件夹")
        if path and path not in self.directories:
            self.directories.append(path)
            item = QTreeWidgetItem([os.path.basename(path), path])
            item.setData(0, Qt.UserRole, path)
            self.dir_tree.addTopLevelItem(item)
            self.scan_btn.setEnabled(True)

    def _remove_directory(self):
        for item in self.dir_tree.selectedItems():
            path = item.data(0, Qt.UserRole)
            if path in self.directories:
                self.directories.remove(path)
            idx = self.dir_tree.indexOfTopLevelItem(item)
            self.dir_tree.takeTopLevelItem(idx)
        self.scan_btn.setEnabled(len(self.directories) > 0)

    def _on_selection_changed(self):
        self.remove_btn.setEnabled(len(self.dir_tree.selectedItems()) > 0)

    def _on_scan(self):
        if not self.directories:
            QMessageBox.warning(self, "提示", "请先添加至少一个文件夹")
            return
        self.scan_btn.setEnabled(False)
        self.scan_btn.setText("扫描中...")
        self.scan_requested.emit(self.directories)

    def on_scan_complete(self, count: int):
        self.video_count = count
        self.scan_btn.setText(f"重新扫描 ({count} 个视频)")
        self.scan_btn.setEnabled(True)
        self.analyze_btn.setEnabled(count > 0)
        self.analyze_btn.setText(f"AI 分析 ({count} 个视频)")

    def on_analysis_complete(self):
        self.analyze_btn.setText("分析完成")
        self.dedup_btn.setEnabled(True)
        self.organize_btn.setEnabled(True)

    def get_config(self) -> dict:
        return {
            "frame_interval_sec": self.frame_interval.value(),
            "max_frames_per_video": self.max_frames.value(),
            "confidence_threshold": self.confidence.value() / 10.0,
            "enable_classify": self.enable_classify.isChecked(),
            "enable_detect": self.enable_detect.isChecked(),
        }

    def set_enabled(self, enabled: bool):
        self.add_btn.setEnabled(enabled)
        self.remove_btn.setEnabled(enabled)
        self.scan_btn.setEnabled(enabled)
        self.analyze_btn.setEnabled(enabled and self.video_count > 0)
        self.dedup_btn.setEnabled(enabled and self.video_count > 0)
        self.organize_btn.setEnabled(enabled and self.video_count > 0)
