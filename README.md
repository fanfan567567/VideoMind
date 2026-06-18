# VideoMind — 视频自动识别与文件夹整理工具

基于 AI 的桌面端视频内容识别与智能文件夹整理软件。

## 功能

- **AI 场景分类** — MobileNetV2 识别 11 大类场景（人物/风景/城市/运动/美食/交通等）
- **物体检测** — YOLOv8-nano 检测 80 类 COCO 物体
- **元数据提取** — 分辨率、编码、时长、码率、帧率
- **智能去重** — 感知哈希检测重复/相似视频
- **自动整理** — 按场景分类/分辨率/时长整理文件夹
- **云端增强** — 可选 GPT-4V / Claude Vision API 更高精度

## 技术栈

| 层 | 技术 |
|---|---|
| GUI | PySide6 (Qt for Python) |
| 视频处理 | OpenCV + FFmpeg |
| 场景分类 | ONNX Runtime + MobileNetV2 |
| 物体检测 | ONNX Runtime + YOLOv8-nano |
| 去重 | 感知哈希 (pHash) |

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 启动应用
python main.py
```

首次运行会自动下载 AI 模型文件到 `models/` 目录（约 20MB）。

## 使用流程

1. 添加文件夹 → 扫描视频
2. AI 分析（场景分类 + 物体检测 + 元数据）
3. 可选：检测重复视频
4. 选择整理规则 → 预览方案 → 执行整理

## 项目结构

```
├── main.py                 # 应用入口
├── engine/                 # 核心引擎
│   ├── scanner.py          # 视频文件扫描
│   ├── analyzer.py         # 综合分析引擎
│   ├── classifier.py       # 场景分类器
│   ├── detector.py         # 物体检测器
│   ├── metadata.py         # 元数据提取
│   ├── dedup.py            # 去重模块
│   └── cloud.py            # 云端 API
├── organizer/              # 整理引擎
│   ├── actions.py          # 文件操作
│   ├── rule_engine.py      # 规则引擎
│   └── templates.py        # 预设模板
└── gui/                    # 界面
    ├── main_window.py      # 主窗口
    ├── scan_panel.py       # 扫描面板
    ├── result_panel.py     # 结果面板
    ├── organize_panel.py   # 整理面板
    └── worker_thread.py    # 后台线程
```

## 支持格式

MP4, MKV, AVI, MOV, WMV, FLV, WebM, TS, M4V, 3GP, MPG, RMVB, DIVX
