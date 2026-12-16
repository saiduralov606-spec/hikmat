"""Istoriya faylini 9:16 kadrga moslash (paneldagi tahrirlash oynasi sozlamalari bo'yicha).

Rasm — Pillow bilan, video — ffmpeg bilan qayta ishlanadi. Natija har doim bir xil:
rasm 1080×1920 JPEG, video 720×1280 H.264 + AAC MP4 (`faststart`): har qanday telefonda,
jumladan iPhone'ning HEVC .MOV videosi Android'da ham ochiladi va hajmi ancha kichrayadi.

Kadrga moslash usullari:
- `cover` — ekranni to'liq to'ldiradi, ortiqcha qismi kesiladi. `zoom` (1–3) kattalashtiradi,
  `focus_x` / `focus_y` (0–1) qaysi qismi ko'rinishini belgilaydi (0.5 — o'rtasi).
- `contain` — kadr butunligicha ko'rinadi, bo'sh joyni o'sha kadrning xira nusxasi to'ldiradi.
"""

import asyncio
import io
import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

from app.services.errors import ServiceError

IMAGE_SIZE = (1080, 1920)
VIDEO_SIZE = (720, 1280)
MAX_VIDEO_SECONDS = 60
FFMPEG_TIMEOUT = 240
JPEG_QUALITY = 85
Image.MAX_IMAGE_PIXELS = 40_000_000


@dataclass(frozen=True)
class Edit:
    fit: Literal["cover", "contain"] = "contain"
    zoom: float = 1.0
    focus_x: float = 0.5
    focus_y: float = 0.5
    trim_start: float = 0.0
    trim_end: float | None = None  # None — oxirigacha
    mute: bool = False

    def checked(self) -> "Edit":
        if self.fit not in ("cover", "contain"):
            raise ServiceError("Kadr usuli noto'g'ri")
        if not 1 <= self.zoom <= 3:
            raise ServiceError("Kattalashtirish 1 dan 3 gacha bo'lsin")
        if not (0 <= self.focus_x <= 1 and 0 <= self.focus_y <= 1):
            raise ServiceError("Kadr joyi noto'g'ri")
        if self.trim_start < 0 or (self.trim_end is not None and self.trim_end <= self.trim_start):
            raise ServiceError("Video kesish vaqti noto'g'ri")
        return self


def _cover_box(src_w: int, src_h: int, out_w: int, out_h: int, e: Edit) -> tuple[int, int, int, int]:
    """Kattalashtirilgan o'lcham va kesish nuqtasi: (yangi eni, yangi bo'yi, x, y). Juft sonlar (H.264 talabi)."""
    scale = max(out_w / src_w, out_h / src_h) * e.zoom
    w = max(out_w, round(src_w * scale / 2) * 2)
    h = max(out_h, round(src_h * scale / 2) * 2)
    x = round((w - out_w) * e.focus_x)
    y = round((h - out_h) * e.focus_y)
    return w, h, x, y


# ---------- Rasm ----------
def process_image(data: bytes, e: Edit) -> bytes:
    try:
        with Image.open(io.BytesIO(data)) as raw:
            img = ImageOps.exif_transpose(raw)
            if img.mode not in ("RGB", "L"):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                rgba = img.convert("RGBA")
                bg.paste(rgba, mask=rgba.getchannel("A"))
                img = bg
            img = img.convert("RGB")
            out_w, out_h = IMAGE_SIZE
            if e.fit == "cover":
                w, h, x, y = _cover_box(img.width, img.height, out_w, out_h, e)
                result = img.resize((w, h), Image.Resampling.LANCZOS).crop((x, y, x + out_w, y + out_h))
            else:
                w, h, x, y = _cover_box(img.width, img.height, out_w, out_h, Edit())
                result = (img.resize((w // 4, h // 4)).crop((x // 4, y // 4, (x + out_w) // 4, (y + out_h) // 4))
                          .filter(ImageFilter.GaussianBlur(10)).resize((out_w, out_h)))
                fg = img.copy()
                fg.thumbnail((out_w, out_h), Image.Resampling.LANCZOS)
                if fg.width < out_w and fg.height < out_h:  # kichik rasm ham kadrga yetkaziladi
                    k = min(out_w / fg.width, out_h / fg.height)
                    fg = img.resize((round(img.width * k), round(img.height * k)), Image.Resampling.LANCZOS)
                result.paste(fg, ((out_w - fg.width) // 2, (out_h - fg.height) // 2))
            out = io.BytesIO()
            result.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
            return out.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
        raise ServiceError("Rasmni o'qib bo'lmadi. Boshqa rasm tanlang") from None


# ---------- Video ----------
def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _run_sync(args: tuple[str, ...]) -> bytes:
    try:
        res = subprocess.run(args, capture_output=True, timeout=FFMPEG_TIMEOUT, check=False)  # noqa: S603
    except subprocess.TimeoutExpired:
        raise ServiceError("Video juda uzoq qayta ishlanmoqda. Qisqaroq video yuklang") from None
    if res.returncode != 0:
        raise ServiceError("Videoni o'qib bo'lmadi. Boshqa video tanlang (MP4 tavsiya etiladi)")
    return res.stdout


async def _run(*args: str) -> bytes:
    # Alohida oqimda: event loop bloklanmaydi (Windows'dagi SelectorEventLoop subprocess'ni bilmaydi)
    return await asyncio.to_thread(_run_sync, args)


async def _probe(path: Path) -> tuple[int, int, float, bool]:
    """(eni, bo'yi, davomiyligi, ovozi bormi). Telefonda burib olingan video uchun eni/bo'yi almashtiriladi."""
    raw = await _run("ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path))
    info = json.loads(raw)
    video = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video:
        raise ServiceError("Faylda video topilmadi")
    w, h = int(video["width"]), int(video["height"])
    rotation = 0
    for side in video.get("side_data_list", []) or []:
        if "rotation" in side:
            rotation = int(float(side["rotation"]))
    rotation = rotation or int(video.get("tags", {}).get("rotate", 0) or 0)
    if abs(rotation) % 180 == 90:
        w, h = h, w
    duration = float(info.get("format", {}).get("duration") or video.get("duration") or 0)
    has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    return w, h, duration, has_audio


def _video_filter(w: int, h: int, e: Edit) -> str:
    out_w, out_h = VIDEO_SIZE
    if e.fit == "cover":
        sw, sh, x, y = _cover_box(w, h, out_w, out_h, e)
        return f"[0:v]scale={sw}:{sh},crop={out_w}:{out_h}:{x}:{y},setsar=1,fps=30[v]"
    bw, bh, bx, by = _cover_box(w, h, out_w, out_h, Edit())
    return (
        f"[0:v]split[a][b];"
        f"[a]scale={bw // 4 * 2}:{bh // 4 * 2},crop={out_w // 2}:{out_h // 2}:{bx // 2}:{by // 2},"
        f"boxblur=20:2,scale={out_w}:{out_h}[bg];"
        f"[b]scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:force_divisible_by=2[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,fps=30[v]"
    )


async def process_video(data: bytes, e: Edit) -> tuple[bytes, float]:
    """Qaytaradi: (MP4 baytlari, davomiyligi soniyada)."""
    if not ffmpeg_available():
        raise ServiceError("Serverda video qayta ishlash dasturi (ffmpeg) yo'q")
    with tempfile.TemporaryDirectory(prefix="story-") as tmp:
        src = Path(tmp) / "in"
        dst = Path(tmp) / "out.mp4"
        src.write_bytes(data)
        w, h, duration, has_audio = await _probe(src)

        start = min(e.trim_start, max(duration - 0.5, 0)) if duration else e.trim_start
        end = min(e.trim_end, duration) if (e.trim_end is not None and duration) else (e.trim_end or duration)
        length = (end - start) if end else MAX_VIDEO_SECONDS
        if length <= 0.3:
            raise ServiceError("Video juda qisqa qoldi. Kesish vaqtini tekshiring")
        length = min(length, MAX_VIDEO_SECONDS)

        args = ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{length:.3f}",
                "-filter_complex", _video_filter(w, h, e), "-map", "[v]"]
        if has_audio and not e.mute:
            args += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "128k", "-ac", "2"]
        args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-profile:v", "high",
                 "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-map_metadata", "-1", str(dst)]
        await _run(*args)
        return dst.read_bytes(), round(length, 2)
