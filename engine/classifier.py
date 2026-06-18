"""
Scene classifier using ONNX Runtime with MobileNetV2.

On first run, the model and label file are downloaded automatically.
"""

from typing import List, Dict, Tuple
import os
import json
import numpy as np
from PIL import Image

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
MODEL_URL = "https://github.com/onnx/models/raw/main/validated/vision/classification/mobilenet/model/mobilenetv2-7.onnx"
MODEL_PATH = os.path.join(MODEL_DIR, "mobilenetv2-7.onnx")
LABELS_PATH = os.path.join(MODEL_DIR, "imagenet_classes.txt")

# Map ImageNet classes to user-friendly categories
IMAGENET_TO_CATEGORY = {
    # Animals
    "animal": ["mammal", "bird", "reptile", "amphibian", "fish", "dog", "cat",
               "horse", "cow", "sheep", "bear", "lion", "tiger", "elephant",
               "zebra", "giraffe", "monkey", "rabbit", "squirrel", "fox", "wolf",
               "insect", "butterfly", "bee", "spider", "snail", "crab", "lobster"],
    # People
    "人物": ["person", "man", "woman", "child", "face", "human", "people",
             "groom", "bride", "player", "athlete", "runner", "swimmer"],
    # Landscape / Nature
    "风景": ["landscape", "mountain", "beach", "lake", "river", "waterfall",
             "forest", "garden", "flower", "tree", "coral", "reef", "valley",
             "cliff", "seashore", "sunset", "sunrise", "sky", "ocean", "sea"],
    # City / Architecture
    "城市": ["city", "building", "skyscraper", "bridge", "street", "tower",
             "palace", "castle", "church", "mosque", "temple", "library",
             "museum", "market", "fountain", "arch", "door", "window"],
    # Sports
    "运动": ["sport", "soccer", "basketball", "tennis", "baseball", "football",
             "swimming", "skiing", "surfing", "boxing", "wrestling", "gymnastics",
             "volleyball", "golf", "racing", "cycling", "stadium", "ball"],
    # Food
    "美食": ["food", "dish", "meal", "fruit", "vegetable", "meat", "cake",
             "bread", "pizza", "pasta", "salad", "soup", "drink", "wine",
             "coffee", "beer", "ice", "cream", "dessert", "breakfast", "lunch"],
    # Vehicles / Transportation
    "交通": ["car", "bus", "truck", "train", "airplane", "boat", "ship",
             "bicycle", "motorcycle", "helicopter", "subway", "taxi", "van",
             "ambulance", "fire", "engine", "vehicle", "wheel", "aircraft"],
    # Technology / Electronics
    "科技": ["computer", "laptop", "phone", "screen", "keyboard", "camera",
             "television", "monitor", "device", "electronic", "robot", "machine"],
    # Art / Entertainment
    "艺术": ["art", "painting", "sculpture", "stage", "theater", "music",
             "instrument", "guitar", "piano", "violin", "drum", "microphone"],
    # Gaming (common in video content)
    "游戏": [],
    # Document / Text / Screen recording
    "文档": ["book", "paper", "document", "text", "letter", "notebook",
             "screen", "web", "website", "menu", "sign", "poster", "billboard"],
}


def _build_index():
    """Build ImageNet-class-ID → category mapping."""
    if not os.path.exists(LABELS_PATH):
        _download_labels()
    with open(LABELS_PATH, "r") as f:
        labels = [line.strip() for line in f.readlines()]

    idx_to_cat = {}
    for idx, label in enumerate(labels):
        label_lower = label.lower().replace("_", " ")
        for cat, keywords in IMAGENET_TO_CATEGORY.items():
            for kw in keywords:
                if kw in label_lower:
                    idx_to_cat[idx] = cat
                    break
            if idx in idx_to_cat:
                break
        if idx not in idx_to_cat:
            idx_to_cat[idx] = "其他"
    return idx_to_cat, labels


def _download_model():
    """Download ONNX model file."""
    import requests
    os.makedirs(MODEL_DIR, exist_ok=True)
    print(f"Downloading MobileNetV2 model to {MODEL_PATH}...")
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


def _download_labels():
    """Download ImageNet class labels."""
    import requests
    os.makedirs(MODEL_DIR, exist_ok=True)
    url = "https://raw.githubusercontent.com/pytorch/hub/master/imagenet_classes.txt"
    resp = requests.get(url)
    resp.raise_for_status()
    with open(LABELS_PATH, "w") as f:
        f.write(resp.text)


class SceneClassifier:
    """MobileNetV2-based scene classifier via ONNX Runtime."""

    INPUT_SIZE = (224, 224)

    def __init__(self):
        import onnxruntime as ort
        if not os.path.exists(MODEL_PATH):
            _download_model()
        self.session = ort.InferenceSession(
            MODEL_PATH, providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name
        self.idx_to_cat, self.labels = _build_index()

    def classify_frame(self, image: Image.Image) -> Tuple[str, float]:
        """Classify a single PIL image frame. Returns (category, confidence)."""
        img = image.convert("RGB").resize(self.INPUT_SIZE)
        arr = np.array(img, dtype=np.float32)
        # MobileNetV2 preprocessing: normalize to [-1, 1]
        arr = (arr / 127.5) - 1.0
        arr = arr.transpose(2, 0, 1)[np.newaxis, ...]

        outputs = self.session.run([self.output_name], {self.input_name: arr})[0][0]
        # Softmax
        exp = np.exp(outputs - np.max(outputs))
        probs = exp / exp.sum()

        top_idx = int(np.argmax(probs))
        confidence = float(probs[top_idx])
        category = self.idx_to_cat.get(top_idx, "其他")
        return category, confidence

    def classify_frames(self, images: List[Image.Image]) -> Tuple[str, float, Dict[str, float]]:
        """Classify multiple frames and vote. Returns (top_category, avg_confidence, {cat: vote_count})."""
        if not images:
            return "未知", 0, {}
        votes = {}
        confidences = {}
        for img in images:
            cat, conf = self.classify_frame(img)
            votes[cat] = votes.get(cat, 0) + 1
            confidences[cat] = max(confidences.get(cat, 0), conf)
        top_cat = max(votes, key=votes.get)
        return top_cat, confidences[top_cat], votes
