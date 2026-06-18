"""
Bottom panel: organize preview and execution controls.
"""

from typing import List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QCheckBox,
    QTextEdit, QGroupBox, QLabel, QFileDialog, QProgressBar,
)
from PySide6.QtCore import Signal

from organizer.actions import ActionLogger


class OrganizePanel(QWidget):
    """Organization preview and execution panel."""

    organize_requested = Signal(str, list, bool)  # base_dir, rules, dry_run
    undo_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # Rule selection
        rule_group = QGroupBox("整理规则")
        rule_layout = QVBoxLayout(rule_group)

        self.rule_category = QCheckBox("按场景分类（风景/人物/运动 等）")
        self.rule_category.setChecked(True)
        rule_layout.addWidget(self.rule_category)

        self.rule_resolution = QCheckBox("按分辨率分类（4K/1080p/720p 等）")
        self.rule_resolution.setChecked(True)
        rule_layout.addWidget(self.rule_resolution)

        self.rule_duration = QCheckBox("按时长分类（短/中/长视频）")
        self.rule_duration.setChecked(False)
        rule_layout.addWidget(self.rule_duration)

        self.rule_dedup = QCheckBox("移除重复文件")
        self.rule_dedup.setChecked(False)
        rule_layout.addWidget(self.rule_dedup)

        layout.addWidget(rule_group)

        # Target directory
        target_row = QHBoxLayout()
        target_row.addWidget(QLabel("目标根目录:"))
        self.target_dir = QLabel("(待选择)")
        self.target_dir.setStyleSheet("color: #666;")
        target_row.addWidget(self.target_dir, stretch=1)
        self.browse_btn = QPushButton("选择...")
        self.browse_btn.clicked.connect(self._browse_target)
        target_row.addWidget(self.browse_btn)
        layout.addLayout(target_row)

        # Action buttons
        btn_row = QHBoxLayout()

        self.preview_btn = QPushButton("预览方案")
        self.preview_btn.clicked.connect(self._on_preview)
        btn_row.addWidget(self.preview_btn)

        self.execute_btn = QPushButton("执行整理")
        self.execute_btn.setStyleSheet(
            "QPushButton { background-color: #107c10; color: white; padding: 8px; "
            "border-radius: 4px; font-weight: bold; }"
            "QPushButton:hover { background-color: #0b5e0b; }"
            "QPushButton:disabled { background-color: #ccc; }"
        )
        self.execute_btn.clicked.connect(self._on_execute)
        self.execute_btn.setEnabled(False)
        btn_row.addWidget(self.execute_btn)

        self.undo_btn = QPushButton("撤销")
        self.undo_btn.clicked.connect(lambda: self.undo_requested.emit())
        self.undo_btn.setEnabled(False)
        btn_row.addWidget(self.undo_btn)

        layout.addLayout(btn_row)

        # Preview area
        preview_label = QLabel("整理预览")
        preview_label.setStyleSheet("font-weight: bold; font-size: 13px; margin-top: 4px;")
        layout.addWidget(preview_label)

        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setMaximumHeight(200)
        self.preview_text.setPlaceholderText("点击「预览方案」查看整理方案...")
        layout.addWidget(self.preview_text)

        # Progress
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

    def _browse_target(self):
        path = QFileDialog.getExistingDirectory(self, "选择整理目标目录")
        if path:
            self.target_dir.setText(path)
            self.target_dir.setStyleSheet("color: #000;")

    def _get_base_dir(self) -> str:
        txt = self.target_dir.text()
        if txt == "(待选择)":
            return ""
        return txt

    def _get_rules(self) -> List[str]:
        rules = []
        if self.rule_category.isChecked():
            rules.append("category")
        if self.rule_resolution.isChecked():
            rules.append("resolution")
        if self.rule_duration.isChecked():
            rules.append("duration")
        if self.rule_dedup.isChecked():
            rules.append("dedup")
        return rules

    def _on_preview(self):
        base_dir = self._get_base_dir()
        if not base_dir:
            self.preview_text.setText("请先选择目标根目录")
            return
        rules = self._get_rules()
        if not rules:
            self.preview_text.setText("请至少选择一项整理规则")
            return
        self.preview_btn.setEnabled(False)
        self.preview_btn.setText("规划中...")
        self.organize_requested.emit(base_dir, rules, True)

    def _on_execute(self):
        base_dir = self._get_base_dir()
        if not base_dir:
            self.preview_text.setText("请先选择目标根目录")
            return
        rules = self._get_rules()
        if not rules:
            self.preview_text.setText("请至少选择一项整理规则")
            return
        self.execute_btn.setEnabled(False)
        self.execute_btn.setText("整理中...")
        self.organize_requested.emit(base_dir, rules, False)

    def show_results(self, logger: ActionLogger):
        """Display preview/execution results from ActionLogger."""
        lines = logger.preview()
        self.preview_text.setText("\n".join(lines))
        self.preview_btn.setEnabled(True)
        self.preview_btn.setText("预览方案")
        self.execute_btn.setEnabled(True)
        self.execute_btn.setText("执行整理")
        self.undo_btn.setEnabled(True)

    def show_error(self, msg: str):
        self.preview_text.setText(f"错误: {msg}")
        self.preview_btn.setEnabled(True)
        self.preview_btn.setText("预览方案")
        self.execute_btn.setEnabled(True)
        self.execute_btn.setText("执行整理")

    def set_enabled(self, enabled: bool):
        for w in [self.rule_category, self.rule_resolution, self.rule_duration,
                   self.rule_dedup, self.browse_btn, self.preview_btn]:
            w.setEnabled(enabled)
        self.execute_btn.setEnabled(enabled)
