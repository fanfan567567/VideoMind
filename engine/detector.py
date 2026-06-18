"""
Object detector using YOLOv8-nano ONNX model.

On first run, the model is downloaded automatically.
"""

from typing import List, Dict, Tuple
import os
import json
import numpy as np
from PIL import Image

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
MODEL_URL = "https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.onnx"
MODEL_PATH = os.path.join(MODEL_DIR, "yolov8n.onnx")

COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
    "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack",
    "umbrella", "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball",
    "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket",
    "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair",
    "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse",
    "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier",
    "toothbrush",
]


def _download_model():
    """Download YOLOv8 nano ONNX model."""
    import requests
    os.makedirs(MODEL_DIR, exist_ok=True)
    print(f"Downloading YOLOv8-nano model to {MODEL_PATH}...")
    resp = requests.get(MODEL_URL, stream=True)
    resp.raise_for_status()
    total = int(resp.headers.get("content-length", 0))
    with open(MODEL_PATH, "wb") as f:
        downloaded = 0
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
            downloaded += len(chunk)
            if total:
                pct = downloaded * 100 // total
                print(f"\r  {pct}% ({downloaded}/{total})", end="", flush=True)
    print("\nDownload complete.")


def _letterbox(img: np.ndarray, new_shape=(640, 640)):
    """Resize and pad image to new_shape, preserving aspect ratio."""
    import cv2
    shape = img.shape[:2]
    r = min(new_shape[0] / shape[0], new_shape[1] / shape[1])
    new_unpad = (int(round(shape[1] * r)), int(round(shape[0] * r)))
    dw = new_shape[1] - new_unpad[0]
    dh = new_shape[0] - new_unpad[1]
    dw /= 2
    dh /= 2
    if shape[::-1] != new_unpad:
        img = cv2.resize(img, new_unpad, interpolation=cv2.INTER_LINEAR)
    top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
    left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
    img = cv2.copyMakeBorder(img, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(114, 114, 114))
    return img


def _nms(boxes, scores, iou_threshold=0.45):
    """Simple NMS."""
    if len(boxes) == 0:
        return []
    x1 = boxes[:, 0]
    y1 = boxes[:, 1]
    x2 = boxes[:, 2]
    y2 = boxes[:, 3]
    areas = (x2 - x1 + 1) * (y2 - y1 + 1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(i)
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0, xx2 - xx1 + 1)
        h = np.maximum(0, yy2 - yy1 + 1)
        inter = w * h
        ovr = inter / (areas[i] + areas[order[1:]] - inter)
        inds = np.where(ovr <= iou_threshold)[0]
        order = order[inds + 1]
    return keep


class ObjectDetector:
    """YOLOv8-nano object detector via ONNX Runtime."""

    INPUT_SIZE = (640, 640)
    CONF_THRESHOLD = 0.35

    def __init__(self):
        import onnxruntime as ort
        if not os.path.exists(MODEL_PATH):
            _download_model()
        self.session = ort.InferenceSession(
            MODEL_PATH, providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

    def detect(self, image: Image.Image) -> List[dict]:
        """Detect objects in a PIL image.

        Returns list of {label, confidence, box: [x1,y1,x2,y2]}.
        """
        import cv2
        img = np.array(image.convert("RGB"))
        img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

        orig_h, orig_w = img.shape[:2]
        input_img = _letterbox(img, self.INPUT_SIZE)
        input_img = input_img.transpose(2, 0, 1)[np.newaxis, ...].astype(np.float32) / 255.0

        outputs = self.session.run([self.output_name], {self.input_name: input_img})[0]
        outputs = np.squeeze(outputs[0])  # shape: (84, 8400)

        # Parse YOLOv8 output format: x,y,w,h + 80 class scores for each of 8400 cells
        predictions = outputs.T  # (8400, 84)
        boxes = []
        scores = []
        class_ids = []

        for pred in predictions:
            class_scores = pred[4:]
            max_score = np.max(class_scores)
            if max_score < self.CONF_THRESHOLD:
                continue
            class_id = int(np.argmax(class_scores))
            cx, cy, w, h = pred[:4]
            x1 = cx - w / 2
            y1 = cy - h / 2
            x2 = cx + w / 2
            y2 = cy + h / 2
            boxes.append([x1, y1, x2, y2])
            scores.append(float(max_score))
            class_ids.append(class_id)

        if not boxes:
            return []

        boxes = np.array(boxes)
        scores = np.array(scores)
        keep = _nms(boxes, scores)

        # Scale back to original image dimensions
        gain = min(self.INPUT_SIZE[0] / orig_w, self.INPUT_SIZE[1] / orig_h)
        pad_w = (self.INPUT_SIZE[0] - orig_w * gain) / 2
        pad_h = (self.INPUT_SIZE[1] - orig_h * gain) / 2

        results = []
        for i in keep:
            x1, y1, x2, y2 = boxes[i]
            x1 = max(0, (x1 - pad_w) / gain)
            y1 = max(0, (y1 - pad_h) / gain)
            x2 = min(orig_w, (x2 - pad_w) / gain)
            y2 = min(orig_h, (y2 - pad_h) / gain)
            results.append({
                "label": COCO_CLASSES[class_ids[i]],
                "confidence": round(scores[i], 3),
                "box": [round(x1), round(y1), round(x2), round(y2)],
            })

        return results

    def detect_aggregate(self, images: List[Image.Image]) -> List[dict]:
        """Detect across multiple frames, aggregate by counting occurrences."""
        if not images:
            return []
        # Only process first and middle frame to save time
        key_frames = [images[0]]
        if len(images) > 1:
            key_frames.append(images[len(images) // 2])

        label_counts = {}
        label_conf = {}
        for img in key_frames:
            results = self.detect(img)
            seen_in_frame = set()
            for r in results:
                lbl = r["label"]
                if lbl not in seen_in_frame:
                    label_counts[lbl] = label_counts.get(lbl, 0) + 1
                    seen_in_frame.add(lbl)
                label_conf[lbl] = max(label_conf.get(lbl, 0), r["confidence"])

        aggregated = []
        for lbl, count in sorted(label_counts.items(), key=lambda x: -x[1]):
            aggregated.append({
                "label": lbl,
                "frame_count": count,
                "confidence": round(label_conf[lbl], 3),
            })
        return aggregated
