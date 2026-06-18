"""
Main application window.

Ties together scan_panel, result_panel, organize_panel, and worker_threads.
"""

from typing import List, Dict, Optional, Tuple
import os
import json
from datetime import datetime

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QStatusBar, QLabel, QProgressBar, QMessageBox, QMenuBar,
    QMenu, QToolBar, QFileDialog, QTreeWidgetItem,
)
from PySide6.QtCore import Qt

from engine.scanner import VideoFile
from gui.scan_panel import ScanPanel
from gui.result_panel import ResultPanel
from gui.organize_panel import OrganizePanel
from gui.worker_thread import (
    ScanWorker, AnalyzeWorker, DedupWorker, OrganizeWorker,
)
from organizer.actions import ActionLogger

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "config.json")


class MainWindow(QMainWindow):
    """VideoMind main window."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("VideoMind — 视频识别与整理工具")
        self.videos: List[VideoFile] = []
        self.duplicate_groups: List[List[VideoFile]] = []
        self._action_logger: Optional[ActionLogger] = None

        self._setup_menu()
        self._setup_ui()
        self._create_status_bar()
        self._load_config()

    def _setup_menu(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件(&F)")
        file_menu.addAction("添加文件夹...", self._add_folder, "Ctrl+O")
        file_menu.addAction("导出结果...", self._export_results)
        file_menu.addSeparator()
        file_menu.addAction("退出(&X)", self.close, "Ctrl+Q")

        help_menu = menubar.addMenu("帮助(&H)")
        help_menu.addAction("关于", self._show_about)

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)

        # Toolbar
        toolbar = QToolBar("主工具栏")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self.tb_scan = toolbar.addAction("扫描")
        self.tb_scan.triggered.connect(self._on_scan_clicked)

        self.tb_analyze = toolbar.addAction("分析")
        self.tb_analyze.triggered.connect(self._on_analyze_clicked)
        self.tb_analyze.setEnabled(False)

        self.tb_dedup = toolbar.addAction("去重")
        self.tb_dedup.triggered.connect(self._on_dedup_clicked)
        self.tb_dedup.setEnabled(False)

        self.tb_stop = toolbar.addAction("停止")
        self.tb_stop.triggered.connect(self._on_stop_clicked)
        self.tb_stop.setEnabled(False)

        # Main splitter: left panel | center + bottom
        main_splitter = QSplitter(Qt.Horizontal)

        # Left panel
        self.scan_panel = ScanPanel()
        self.scan_panel.setFixedWidth(280)
        main_splitter.addWidget(self.scan_panel)

        # Right side: result + organize (vertical split)
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        vert_splitter = QSplitter(Qt.Vertical)

        self.result_panel = ResultPanel()
        vert_splitter.addWidget(self.result_panel)

        self.organize_panel = OrganizePanel()
        vert_splitter.addWidget(self.organize_panel)

        vert_splitter.setStretchFactor(0, 3)
        vert_splitter.setStretchFactor(1, 1)

        right_layout.addWidget(vert_splitter)
        main_splitter.addWidget(right_widget)

        main_splitter.setStretchFactor(0, 0)
        main_splitter.setStretchFactor(1, 1)

        layout.addWidget(main_splitter)

        # --- Connect signals ---
        self.scan_panel.scan_requested.connect(self._start_scan)
        self.scan_panel.analyze_requested.connect(self._start_analyze)
        self.scan_panel.dedup_requested.connect(self._start_dedup)
        self.scan_panel.organize_requested.connect(
            lambda: self.organize_panel._on_preview()
        )
        self.organize_panel.organize_requested.connect(self._start_organize)
        self.organize_panel.undo_requested.connect(self._undo_organize)

    def _create_status_bar(self):
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self.status_label = QLabel("就绪")
        self.status_bar.addWidget(self.status_label, 1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(200)
        self.progress_bar.setVisible(False)
        self.status_bar.addPermanentWidget(self.progress_bar)

    # ── Slots ──────────────────────────────────────────────

    def _add_folder(self):
        self.scan_panel._add_directory()

    def _on_scan_clicked(self):
        self.scan_panel._on_scan()

    def _on_analyze_clicked(self):
        self._start_analyze()

    def _on_dedup_clicked(self):
        self._start_dedup()

    def _on_stop_clicked(self):
        if self._analyze_worker and self._analyze_worker.isRunning():
            self._analyze_worker.cancel()
        self.status_label.setText("已停止")
        self._set_busy(False)

    # ── Scan ───────────────────────────────────────────────

    def _start_scan(self, directories: List[str]):
        self.status_label.setText(f"正在扫描 {len(directories)} 个文件夹...")
        self._set_busy(True)

        self._scan_worker = ScanWorker(directories)
        self._scan_worker.progress.connect(self._on_scan_progress)
        self._scan_worker.finished.connect(self._on_scan_finished)
        self._scan_worker.error.connect(self._on_error)
        self._scan_worker.start()

    def _on_scan_progress(self, count: int, msg: str):
        self.status_label.setText(msg)

    def _on_scan_finished(self, videos: List[VideoFile]):
        self.videos = videos
        self.result_panel.set_videos(videos)
        self.scan_panel.on_scan_complete(len(videos))
        self.tb_analyze.setEnabled(len(videos) > 0)
        self._set_busy(False)
        self._save_config()

    # ── Analyze ────────────────────────────────────────────

    def _start_analyze(self):
        if not self.videos:
            QMessageBox.warning(self, "提示", "请先扫描视频文件")
            return

        config = self.scan_panel.get_config()
        self.status_label.setText(f"正在分析 {len(self.videos)} 个视频...")
        self.progress_bar.setMaximum(len(self.videos))
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)
        self._set_busy(True)

        self._analyze_worker = AnalyzeWorker(self.videos, config)
        self._analyze_worker.progress.connect(self._on_analyze_progress)
        self._analyze_worker.video_done.connect(self._on_video_done)
        self._analyze_worker.all_done.connect(self._on_analyze_all_done)
        self._analyze_worker.error.connect(self._on_error)
        self._analyze_worker.start()

    def _on_analyze_progress(self, current: int, total: int, vf: VideoFile):
        self.progress_bar.setValue(current)
        self.status_label.setText(f"分析中: {current}/{total} — {vf.name}")

    def _on_video_done(self, vf: VideoFile):
        self.result_panel.update_video(vf)

    def _on_analyze_all_done(self, videos: List[VideoFile]):
        self.videos = videos
        self.progress_bar.setVisible(False)
        self.status_label.setText(f"分析完成: {len(videos)} 个视频")
        self.scan_panel.on_analysis_complete()
        self.tb_dedup.setEnabled(True)
        self.organize_panel.set_enabled(True)
        self._set_busy(False)
        self._save_config()

    # ── Dedup ──────────────────────────────────────────────

    def _start_dedup(self):
        if not self.videos:
            return
        self.status_label.setText("正在检测重复视频...")
        self._set_busy(True)

        self._dedup_worker = DedupWorker(self.videos)
        self._dedup_worker.progress.connect(lambda m: self.status_label.setText(m))
        self._dedup_worker.finished.connect(self._on_dedup_finished)
        self._dedup_worker.error.connect(self._on_error)
        self._dedup_worker.start()

    def _on_dedup_finished(self, videos: List[VideoFile], groups: List[List[VideoFile]]):
        self.videos = videos
        self.duplicate_groups = groups
        dup_count = sum(len(g) - 1 for g in groups)
        self.status_label.setText(
            f"去重完成: 发现 {len(groups)} 组相似视频，{dup_count} 个疑似重复"
        )
        self._set_busy(False)

    # ── Organize ───────────────────────────────────────────

    def _start_organize(self, base_dir: str, rules: List[str], dry_run: bool):
        if not self.videos:
            return
        self.status_label.setText("规划整理方案..." if dry_run else "正在整理文件...")
        self._set_busy(True)

        self._organize_worker = OrganizeWorker(self.videos, base_dir, rules, dry_run)
        self._organize_worker.progress.connect(
            lambda m: self.status_label.setText(m)
        )
        self._organize_worker.finished.connect(self._on_organize_finished)
        self._organize_worker.error.connect(self._on_error)
        self._organize_worker.start()

    def _on_organize_finished(self, logger: ActionLogger):
        self._action_logger = logger
        self.organize_panel.show_results(logger)
        # Check if any action was actually executed
        executed = any(a.completed for a in logger.actions)
        label = "执行完成" if executed else "预览方案"
        self.status_label.setText(f"{label}: {len(logger.actions)} 项操作")
        self._set_busy(False)

    def _undo_organize(self):
        if self._action_logger:
            self._action_logger.undo_last()
            self.organize_panel.show_results(self._action_logger)
            self.status_label.setText("已撤销最后一项操作")

    # ── Helpers ────────────────────────────────────────────

    def _on_error(self, msg: str):
        QMessageBox.critical(self, "错误", msg)
        self.status_label.setText(f"错误: {msg[:80]}")
        self._set_busy(False)

    def _set_busy(self, busy: bool):
        self.scan_panel.set_enabled(not busy)
        self.tb_stop.setEnabled(busy)

    def _export_results(self):
        if not self.videos:
            QMessageBox.warning(self, "提示", "没有可导出的结果")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出结果", f"videomind_results_{datetime.now():%Y%m%d_%H%M}.json",
            "JSON 文件 (*.json)"
        )
        if not path:
            return
        data = []
        for vf in self.videos:
            data.append({
                "name": vf.name,
                "path": vf.path,
                "size_mb": round(vf.size_bytes / (1024 * 1024), 1),
                "width": vf.width,
                "height": vf.height,
                "duration_sec": vf.duration_sec,
                "fps": vf.fps,
                "codec": vf.codec,
                "category": vf.category,
                "category_confidence": vf.category_confidence,
                "objects": [o["label"] for o in vf.objects[:10]],
                "is_duplicate": getattr(vf, "is_duplicate", False),
                "error": vf.error,
            })
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.status_label.setText(f"结果已导出到: {path}")

    def _show_about(self):
        QMessageBox.about(
            self, "关于 VideoMind",
            "<h2>VideoMind v1.0</h2>"
            "<p>视频自动识别与文件夹整理工具</p>"
            "<p>功能：</p>"
            "<ul>"
            "<li>AI 场景分类（MobileNetV2）</li>"
            "<li>物体检测（YOLOv8-nano）</li>"
            "<li>视频元数据提取</li>"
            "<li>智能去重</li>"
            "<li>自动文件夹整理</li>"
            "</ul>"
            "<p>支持格式: MP4, MKV, AVI, MOV, WMV, FLV, WebM 等</p>"
        )

    # ── Config persistence ─────────────────────────────────

    def _load_config(self):
        if not os.path.exists(CONFIG_PATH):
            return
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
            dirs = config.get("scan_directories", [])
            for d in dirs:
                if os.path.isdir(d):
                    self.scan_panel.directories.append(d)
                    item = QTreeWidgetItem([os.path.basename(d), d])
                    item.setData(0, Qt.UserRole, d)
                    self.scan_panel.dir_tree.addTopLevelItem(item)
            if self.scan_panel.directories:
                self.scan_panel.scan_btn.setEnabled(True)

            self.scan_panel.frame_interval.setValue(
                config.get("frame_interval_sec", 5))
            self.scan_panel.max_frames.setValue(
                config.get("max_frames_per_video", 20))
            self.scan_panel.confidence.setValue(
                int(config.get("confidence_threshold", 0.3) * 10))
        except Exception:
            pass

    def _save_config(self):
        config = {
            "scan_directories": self.scan_panel.directories,
            "frame_interval_sec": self.scan_panel.frame_interval.value(),
            "max_frames_per_video": self.scan_panel.max_frames.value(),
            "confidence_threshold": self.scan_panel.confidence.value() / 10.0,
            "dedup_threshold": 8,
            "organize_mode": "preview",
            "organize_rules": self.organize_panel._get_rules(),
            "cloud_api": {"enabled": False, "provider": "openai", "api_key": ""},
            "language": "zh",
        }
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def closeEvent(self, event):
        self._save_config()
        super().closeEvent(event)
