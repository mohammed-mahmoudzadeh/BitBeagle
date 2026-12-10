"""Browser-friendly video playback.

Browsers only play a handful of codec/container combinations.  Everything
else (MKV/AVI/FLV/WMV/TS, HEVC on Chrome, AC3/DTS audio, 10-bit H.264 ...)
fails with a generic media error.  This module lets the web player play any
video the server can read:

  direct     file is already browser-compatible -> served as-is with Range
  remux      video stream is fine, container/audio is not -> repackaged to
             fragmented MP4 on the fly (video copied, nearly free on CPU)
  transcode  video codec is not playable -> H.264/AAC fragmented MP4 on the fly

Remux/transcode need `ffmpeg` on the sharing device (desktop).  Without it,
everything falls back to `direct` and the player shows a helpful message.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
from functools import lru_cache
from pathlib import Path

from flask import Response, abort, jsonify, request

from .config import FFMPEG_BIN, FFPROBE_BIN, PREVIEW_VIDEO
from .probe import make_info
from .utils import get_ext, safe_path

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

# Live conversions are CPU heavy: cap how many run at once.
MAX_CONVERSIONS = 2
_slots = threading.BoundedSemaphore(MAX_CONVERSIONS)

DIRECT_CONTAINERS = {"mp4", "m4v", "mov", "webm", "ogv"}
SAFE_AUDIO = {"aac", "mp3", "opus", "vorbis", "flac"}
# Audio codecs that can be stream-copied into MP4.
COPY_AUDIO = {"aac", "mp3", "opus", "flac"}
PIX_OK = {"yuv420p", "yuvj420p", ""}


# ------------------------------------------------------------
# Probing
# ------------------------------------------------------------
def _fps(rate: str | None) -> float:
    try:
        num, _, den = (rate or "0/1").partition("/")
        d = float(den or 1)
        return round(float(num) / d, 2) if d else 0.0
    except (TypeError, ValueError):
        return 0.0


def _rotation(stream: dict) -> int:
    try:
        r = int(float((stream.get("tags") or {}).get("rotate", 0)))
    except (TypeError, ValueError):
        r = 0
    for sd in stream.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                r = int(float(sd["rotation"]))
            except (TypeError, ValueError):
                pass
    return r


@lru_cache(maxsize=512)
def _probe(path_str: str, mtime: float, size: int) -> dict | None:
    info = {"vcodec": "", "acodec": "", "pix_fmt": "", "duration": 0.0,
            "width": 0, "height": 0, "fps": 0.0, "bitrate": 0, "rotation": 0}
    got = False
    if FFPROBE_BIN:
        try:
            r = subprocess.run(
                [FFPROBE_BIN, "-v", "error", "-print_format", "json",
                 "-show_streams", "-show_format", path_str],
                capture_output=True, text=True, timeout=25,
                creationflags=_NO_WINDOW,
            )
            if r.returncode == 0 and r.stdout.strip():
                data = json.loads(r.stdout)
                for s in data.get("streams", []):
                    if s.get("codec_type") == "video" and not info["vcodec"]:
                        # skip cover-art "video" streams
                        if s.get("disposition", {}).get("attached_pic"):
                            continue
                        info["vcodec"] = (s.get("codec_name") or "").lower()
                        info["pix_fmt"] = (s.get("pix_fmt") or "").lower()
                        info["width"] = int(s.get("width") or 0)
                        info["height"] = int(s.get("height") or 0)
                        info["fps"] = _fps(s.get("avg_frame_rate") or s.get("r_frame_rate"))
                        info["rotation"] = _rotation(s)
                    elif s.get("codec_type") == "audio" and not info["acodec"]:
                        info["acodec"] = (s.get("codec_name") or "").lower()
                try:
                    info["duration"] = float(data.get("format", {}).get("duration") or 0)
                    info["bitrate"] = int(data.get("format", {}).get("bit_rate") or 0)
                except (TypeError, ValueError):
                    pass
                got = True
        except (subprocess.SubprocessError, json.JSONDecodeError, OSError, ValueError):
            pass

    if not info["duration"] and FFMPEG_BIN:
        # ffprobe missing: ffmpeg can still tell us the duration.
        try:
            r = subprocess.run(
                [FFMPEG_BIN, "-hide_banner", "-i", path_str],
                capture_output=True, text=True, timeout=25,
                creationflags=_NO_WINDOW,
            )
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr or "")
            if m:
                h, mi, s = m.groups()
                info["duration"] = int(h) * 3600 + int(mi) * 60 + float(s)
        except (subprocess.SubprocessError, OSError):
            pass

    return info if (got or info["duration"]) else None


def analyze(path: Path) -> dict | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return _probe(str(path), st.st_mtime, st.st_size)


@lru_cache(maxsize=1024)
def _keyframe_before(path_str: str, t10: int) -> float:
    """Last video keyframe at or before t (t10 = t*10, rounded, for caching).

    Stream-copy (remux) can only start on a keyframe, so the player must know
    the *real* start time to keep its timeline in sync.
    """
    t = t10 / 10.0
    if t <= 0:
        return 0.0
    if not FFPROBE_BIN:
        return t
    for window in (60.0, 600.0):
        lo = max(0.0, t - window)
        try:
            r = subprocess.run(
                [FFPROBE_BIN, "-v", "error", "-select_streams", "v:0",
                 "-read_intervals", f"{lo:.3f}%{t + 0.05:.3f}",
                 "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0",
                 path_str],
                capture_output=True, text=True, timeout=30,
                creationflags=_NO_WINDOW,
            )
        except (subprocess.SubprocessError, OSError):
            break
        best = None
        for line in (r.stdout or "").splitlines():
            parts = line.strip().split(",")
            if len(parts) < 2 or "K" not in parts[1]:
                continue
            try:
                pts = float(parts[0])
            except ValueError:
                continue
            if pts <= t + 0.05 and (best is None or pts > best):
                best = pts
        if best is not None:
            return best
        if lo == 0.0:
            return 0.0
    return t


# ------------------------------------------------------------
# Decision
# ------------------------------------------------------------
def decide(info: dict | None, ext: str, caps: dict, force: str = "") -> str:
    """Return 'direct' | 'remux' | 'transcode' for this file + browser."""
    if force in ("remux", "transcode"):
        return force
    if not info or not info.get("vcodec"):
        return "direct"

    v = info["vcodec"]
    a = info["acodec"]

    v_ok = (
        (v == "h264")
        or (v == "vp8")
        or (v == "vp9" and caps.get("vp9"))
        or (v == "av1" and caps.get("av1"))
        or (v == "hevc" and caps.get("hevc"))
    ) and info["pix_fmt"] in PIX_OK
    a_ok = (not a) or a in SAFE_AUDIO or (a in ("ac3", "eac3") and caps.get("ac3"))

    if v_ok and a_ok and ext in DIRECT_CONTAINERS:
        return "direct"
    # Video can be copied into MP4 (VP8/Theora/MPEG-4/etc. cannot).
    if v_ok and v in ("h264", "hevc", "vp9", "av1"):
        return "remux"
    return "transcode"


# ------------------------------------------------------------
# ffmpeg command
# ------------------------------------------------------------
def _build_cmd(path: Path, mode: str, info: dict | None, start: float) -> list[str]:
    cmd = [FFMPEG_BIN, "-hide_banner", "-loglevel", "error", "-nostdin"]
    if start > 0:
        # Remux can only start on a keyframe.  `start` is that keyframe (see
        # /api/keyframe); begin a hair before it and drop earlier packets so
        # the stream starts exactly there instead of at an older keyframe.
        ss = max(0.0, start - 0.04) if mode == "remux" else start
        cmd += ["-ss", f"{ss:.3f}"]
    cmd += ["-i", str(path), "-map", "0:v:0", "-map", "0:a:0?", "-sn", "-dn"]

    acodec = (info or {}).get("acodec", "")
    if mode == "remux":
        cmd += ["-c:v", "copy", "-copypriorss", "0", "-avoid_negative_ts", "make_zero"]
        if (info or {}).get("vcodec") == "hevc":
            cmd += ["-tag:v", "hvc1"]
        if acodec in COPY_AUDIO:
            cmd += ["-c:a", "copy"]
        else:
            cmd += ["-c:a", "aac", "-b:a", "192k", "-ac", "2"]
    else:
        cmd += [
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-profile:v", "high",
            # cap at 1080p, keep both dimensions even
            "-vf", "scale=trunc(min(1920\\,iw)/2)*2:-2",
            "-c:a", "aac", "-b:a", "160k", "-ac", "2",
        ]
    cmd += [
        "-movflags", "frag_keyframe+empty_moov+default_base_moof",
        "-f", "mp4", "pipe:1",
    ]
    return cmd


class _Job:
    """Owns one ffmpeg process + one concurrency slot; release() is idempotent."""

    def __init__(self, proc: subprocess.Popen):
        self.proc = proc
        self._lock = threading.Lock()
        self._done = False

    def release(self):
        with self._lock:
            if self._done:
                return
            self._done = True
        try:
            self.proc.kill()
        except Exception:
            pass
        try:
            self.proc.stdout.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=3)
        except Exception:
            pass
        _slots.release()


def _iter_job(job: _Job):
    try:
        while True:
            chunk = job.proc.stdout.read1(64 * 1024)
            if not chunk:
                break
            yield chunk
    finally:
        job.release()


# ------------------------------------------------------------
# Routes
# ------------------------------------------------------------
def _caps_from_request() -> dict:
    return {k: request.args.get(k) == "1" for k in ("hevc", "vp9", "av1", "ac3")}


def _video_path_from_request() -> Path:
    path = safe_path(request.args.get("p", ""))
    if not path.is_file():
        abort(404)
    if get_ext(path.name) not in PREVIEW_VIDEO:
        abort(400)
    return path


def register_playback_routes(app) -> None:

    @app.route("/api/playinfo")
    def api_playinfo():
        path = _video_path_from_request()
        info = analyze(path)
        mode = decide(info, get_ext(path.name), _caps_from_request(),
                      request.args.get("force", ""))
        if mode != "direct" and not FFMPEG_BIN:
            mode = "direct"
        i = info or {}
        dims = make_info(i.get("width", 0), i.get("height", 0),
                         i.get("rotation", 0)) if i.get("height") else {}
        resp = jsonify(
            mode=mode,
            duration=i.get("duration", 0),
            vcodec=i.get("vcodec", ""),
            acodec=i.get("acodec", ""),
            fps=i.get("fps", 0),
            bitrate=i.get("bitrate", 0),
            width=dims.get("width", 0),
            height=dims.get("height", 0),
            label=dims.get("label", ""),
            standard=dims.get("standard", ""),
            ffmpeg=bool(FFMPEG_BIN),
        )
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/api/keyframe")
    def api_keyframe():
        """Where a remuxed stream requested at ?t= will really start."""
        path = _video_path_from_request()
        try:
            t = max(0.0, float(request.args.get("t", "0")))
        except ValueError:
            t = 0.0
        kf = _keyframe_before(str(path), int(round(t * 10)))
        resp = jsonify(t=kf)
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/api/stream")
    def api_stream():
        if not FFMPEG_BIN:
            abort(501)
        path = _video_path_from_request()
        mode = request.args.get("mode", "transcode")
        if mode not in ("remux", "transcode"):
            abort(400)
        try:
            start = max(0.0, float(request.args.get("t", "0")))
        except ValueError:
            start = 0.0

        if not _slots.acquire(blocking=False):
            return Response(
                "Too many videos are being converted right now. Try again shortly.",
                status=503, headers={"Retry-After": "5"},
            )
        try:
            proc = subprocess.Popen(
                _build_cmd(path, mode, analyze(path), start),
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL, creationflags=_NO_WINDOW,
            )
        except OSError:
            _slots.release()
            abort(500)

        job = _Job(proc)
        resp = Response(_iter_job(job), status=200, mimetype="video/mp4",
                        direct_passthrough=True)
        resp.call_on_close(job.release)
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["Accept-Ranges"] = "none"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp
