"""
Optional cloud vision API integration for enhanced video understanding.

Supports OpenAI GPT-4 Vision and Anthropic Claude Vision APIs.
"""

from typing import List, Dict, Tuple
import base64
import os
import json
import requests
from PIL import Image
import io


def encode_frame(image: Image.Image, format: str = "JPEG", quality: int = 70) -> str:
    """Encode a PIL Image to base64 data URL."""
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format=format, quality=quality)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


class CloudAnalyzer:
    """Cloud-based video content analyzer.

    Can be used as a fallback or enhancement for local model results.
    """

    def __init__(self, provider: str = "openai", api_key: str = ""):
        self.provider = provider
        self.api_key = api_key

    def analyze_frames(self, images: List[Image.Image]) -> dict:
        """Send frames to cloud API for content analysis.

        Returns {category, description, objects, tags, confidence}.
        """
        if self.provider == "openai":
            return self._analyze_openai(images)
        elif self.provider == "anthropic":
            return self._analyze_anthropic(images)
        else:
            return {"error": f"Unknown provider: {self.provider}"}

    def _analyze_openai(self, images: List[Image.Image]) -> dict:
        if not self.api_key:
            return {"error": "No API key configured"}

        frames = images[:3]  # Limit to 3 frames
        content = [{
            "type": "text",
            "text": (
                "Analyze these video frames and return a JSON object with:\n"
                "- category: one of [人物, 动物, 风景, 城市, 运动, 美食, 交通, 科技, 艺术, 游戏, 文档, 其他]\n"
                "- description: brief description in Chinese (one sentence)\n"
                "- objects: list of visible objects\n"
                "- tags: 3-5 relevant tags\n"
                "- is_screen_recording: boolean\n"
                "Respond with ONLY the JSON object, no markdown, no extra text."
            )
        }]
        for img in frames:
            b64 = encode_frame(img)
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "low"}
            })

        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": "gpt-4o",
                "messages": [{"role": "user", "content": content}],
                "max_tokens": 300,
                "temperature": 0,
            },
            timeout=60,
        )
        if resp.status_code != 200:
            return {"error": f"API error {resp.status_code}: {resp.text[:200]}"}

        try:
            text = resp.json()["choices"][0]["message"]["content"]
            text = text.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1].rsplit("\n```", 1)[0]
            return json.loads(text)
        except (json.JSONDecodeError, KeyError) as e:
            return {"error": f"Parse error: {e}", "raw": text}

    def _analyze_anthropic(self, images: List[Image.Image]) -> dict:
        if not self.api_key:
            return {"error": "No API key configured"}

        frames = images[:3]
        content_blocks = [{
            "type": "text",
            "text": (
                "Analyze these video frames and return ONLY a JSON object (no markdown, no extra text):\n"
                '{"category": "one of [人物, 动物, 风景, 城市, 运动, 美食, 交通, 科技, 艺术, 游戏, 文档, 其他]", '
                '"description": "brief Chinese description", '
                '"objects": ["obj1", "obj2"], '
                '"tags": ["tag1", "tag2", "tag3"], '
                '"is_screen_recording": false}'
            )
        }]
        for img in frames:
            b64 = encode_frame(img)
            content_blocks.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": b64,
                }
            })

        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            json={
                "model": "claude-sonnet-4-6",
                "max_tokens": 300,
                "messages": [{"role": "user", "content": content_blocks}],
            },
            timeout=60,
        )
        if resp.status_code != 200:
            return {"error": f"API error {resp.status_code}: {resp.text[:200]}"}

        try:
            text = resp.json()["content"][0]["text"]
            text = text.strip()
            if text.startswith("```"):
                text = text.split("\n", 1)[1].rsplit("\n```", 1)[0]
            return json.loads(text)
        except (json.JSONDecodeError, KeyError, IndexError) as e:
            return {"error": f"Parse error: {e}"}
