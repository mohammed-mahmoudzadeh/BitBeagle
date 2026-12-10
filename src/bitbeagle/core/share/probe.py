"""Video probing — cross-platform.

- Android: MediaMetadataRetriever (pyjnius, part of the OS)
- Desktop: pymediainfo (bundled MediaInfo, no external binary needed)
- Fallback: ffprobe binary if pymediainfo is unavailable
- Final fallback: None (no badge shown)
"""
from __future__ import annotations

import json
import subprocess
from functools import lru_cache
from pathlib import Path

from .config import (
    IS_ANDROID, MEDIAINFO_BIN, FFPROBE_BIN, QUALITY_LABELS,
)


# ============================================================
# Quality labels
# ============================================================
_TOLERANCE = 0.95   # 1076p / 1072p etc. still count as 1080p


def effective_height(width: int, height: int) -> int:
    """Height used to classify quality.

    - portrait clips (phones) are classified by their *short* side, not by
      their 1920px height (a 1080x1920 clip is 1080p, not "2160p")
    - letterboxed movies (1920x800) are classified by width as a 16:9 frame
      (that is 1080p, not "800p")
    """
    if width and height:
        long_side, short_side = max(width, height), min(width, height)
        return max(short_side, round(long_side * 9 / 16))
    return height or 0


def quality_label_from_height(h: int) -> str:
    for height, label in QUALITY_LABELS:
        if h >= height * _TOLERANCE:
            return label
    return f"{h}p"


def standard_name_from_height(h: int) -> str:
    for limit, name in ((4320, "8K"), (2160, "4K"), (1440, "2K"),
                        (1080, "FHD"), (720, "HD")):
        if h >= limit * _TOLERANCE:
            return name
    return "SD"


def make_info(width: int, height: int, rotation: int = 0) -> dict:
    """Build the probe result from the *stored* size + rotation metadata."""
    width, height = int(width or 0), int(height or 0)
    if int(rotation or 0) % 180 == 90:          # phone clips are often rotated
        width, height = height, width
    eff = effective_height(width, height)
    return {
        "width": width,
        "height": height,
        "label": quality_label_from_height(eff),
        "standard": standard_name_from_height(eff),
    }


# ============================================================
# Android path — MediaMetadataRetriever (no binary)
# ============================================================
def _probe_android(path_str: str):
    try:
        from jnius import autoclass
    except ImportError:
        return None

    try:
        R = autoclass("android.media.MediaMetadataRetriever")
        retriever = R()
        try:
            retriever.setDataSource(path_str)
            h_s = retriever.extractMetadata(R.METADATA_KEY_VIDEO_HEIGHT)
            w_s = retriever.extractMetadata(R.METADATA_KEY_VIDEO_WIDTH)
            if not h_s:
                return None
            height = int(h_s)
            width = int(w_s) if w_s else 0
            if height <= 0:
                return None
            try:
                rot = int(retriever.extractMetadata(
                    R.METADATA_KEY_VIDEO_ROTATION) or 0)
            except Exception:
                rot = 0
            return make_info(width, height, rot)
        finally:
            try:
                retriever.release()
            except Exception:
                pass
    except Exception:
        return None


# ============================================================
# Desktop path 1 — pymediainfo (bundled MediaInfo)
# ============================================================
def _probe_pymediainfo(path_str: str):
    try:
        from pymediainfo import MediaInfo
    except ImportError:
        return None

    try:
        info = MediaInfo.parse(path_str)
        for track in info.video_tracks:
            if track.height:
                height = int(track.height)
                width = int(track.width) if track.width else 0
                try:
                    rot = int(float(getattr(track, "rotation", 0) or 0))
                except (TypeError, ValueError):
                    rot = 0
                return make_info(width, height, rot)
    except Exception:
        return None
    return None


# ============================================================
# Desktop path 2 — ffprobe binary fallback
# ============================================================
def _probe_ffprobe(path_str: str):
    if not FFPROBE_BIN:
        return None

    try:
        cmd = [
            FFPROBE_BIN, "-v", "quiet", "-print_format", "json",
            "-show_streams", path_str,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if result.returncode != 0 or not result.stdout.strip():
            return None
        data = json.loads(result.stdout)

        video = next(
            (s for s in data.get("streams", []) if s.get("codec_type") == "video"),
            None,
        )
        if not video or not video.get("height"):
            return None

        height = int(video["height"])
        width = int(video.get("width", 0))
        rot = 0
        try:
            rot = int(float((video.get("tags") or {}).get("rotate", 0)))
        except (TypeError, ValueError):
            pass
        for sd in video.get("side_data_list") or []:
            if "rotation" in sd:
                try:
                    rot = int(float(sd["rotation"]))
                except (TypeError, ValueError):
                    pass
        return make_info(width, height, rot)
    except (subprocess.SubprocessError, json.JSONDecodeError, OSError, ValueError):
        return None


# ============================================================
# Public API
# ============================================================
@lru_cache(maxsize=1024)
def probe_video(path_str: str, mtime: float):
    """Return {width, height, label, standard} or None.

    Cached by (path, mtime) so a file's mtime bump forces a re-probe.
    """
    if IS_ANDROID:
        return _probe_android(path_str)

    info = _probe_pymediainfo(path_str)
    if info:
        return info

    return _probe_ffprobe(path_str)


def probe_video_path(p: Path):
    try:
        mtime = p.stat().st_mtime
    except OSError:
        return None
    return probe_video(str(p), mtime)


def clear_probe_cache() -> None:
    """Force the next probe to actually run (drop the lru_cache)."""
    probe_video.cache_clear()
