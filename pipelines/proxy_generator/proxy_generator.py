#!/usr/bin/env python3
"""
FFmpeg Batch Proxy Generator & Frame-Parity Verifier
---------------------------------------------------
Scans an input directory for raw camera footage (.mp4, .mov, .mxf),
extracts stream metadata via ffprobe, generates lightweight 720p H.264/ProRes
editing proxies while preserving aspect ratio and audio streams, and runs an
automated frame-count verification check on every generated proxy.
"""

import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mxf", ".mkv", ".avi"}


def probe_media(file_path: Path) -> Optional[Dict]:
    """Extract resolution, frame rate, and frame count using ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,nb_frames,codec_name",
        "-show_entries", "format=duration",
        "-of", "json",
        str(file_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        data = json.loads(result.stdout)
        stream = data["streams"][0]
        fmt = data.get("format", {})

        # Parse frame rate fraction (e.g., "24000/1001" -> 23.976)
        num, den = map(int, stream["r_frame_rate"].split("/"))
        fps = num / den if den else 0

        # Fallback frame count estimation if nb_frames is missing (common in MXF/MOV)
        nb_frames = stream.get("nb_frames")
        if nb_frames and nb_frames.isdigit():
            frame_count = int(nb_frames)
        else:
            duration = float(fmt.get("duration", 0))
            frame_count = round(duration * fps)

        return {
            "width": int(stream["width"]),
            "height": int(stream["height"]),
            "fps": round(fps, 3),
            "r_frame_rate": stream["r_frame_rate"],
            "frame_count": frame_count,
            "codec": stream.get("codec_name", "unknown"),
        }
    except Exception as e:
        logging.error(f"Failed to probe {file_path.name}: {e}")
        return None


def build_scale_filter(width: int, height: int, target_short_edge: int = 720) -> str:
    """
    Maintain aspect ratio for both landscape (16:9) and vertical (9:16) footage,
    ensuring output dimensions are divisible by 2 for H.264/YUV420p compatibility.
    """
    if width >= height:
        return f"scale=-2:{target_short_edge}"
    return f"scale={target_short_edge}:-2"


def generate_proxy(
    input_path: Path,
    output_path: Path,
    meta: Dict,
    codec: str = "h264",
    crf: int = 23,
    burn_filename: bool = False,
) -> bool:
    """Transcode source clip into an editing proxy using FFmpeg."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    scale_filter = build_scale_filter(meta["width"], meta["height"], target_short_edge=720)

    vf_chain = [scale_filter]
    if burn_filename:
        safe_name = input_path.stem.replace(":", "\\:")
        vf_chain.append(
            f"drawtext=text='{safe_name}':fontcolor=white:fontsize=20:"
            f"box=1:boxcolor=black@0.5:boxborderw=5:x=20:y=20"
        )

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(input_path)]

    if codec == "prores":
        # Apple ProRes 422 Proxy (ideal for DaVinci Resolve / FCP)
        cmd.extend([
            "-vf", ",".join(vf_chain),
            "-c:v", "prores_ks",
            "-profile:v", "0",
            "-vendor", "apl0",
            "-pix_fmt", "yuv422p10le",
            "-c:a", "pcm_s16le",
        ])
    else:
        # Lightweight 720p H.264 Proxy (intra-friendly GOP for smooth scrubbing)
        cmd.extend([
            "-vf", ",".join(vf_chain),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", str(crf),
            "-g", "8",  # Short GOP for responsive timeline scrubbing
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
        ])

    cmd.append(str(output_path))

    try:
        subprocess.run(cmd, check=True)
        return True
    except subprocess.CalledProcessError as e:
        logging.error(f"FFmpeg failed on {input_path.name}: {e}")
        return False


def verify_proxy(source_meta: Dict, proxy_path: Path) -> bool:
    """Verify generated proxy exists and matches source frame count within ±1 frame."""
    if not proxy_path.exists() or proxy_path.stat().st_size == 0:
        logging.error(f"Verification failed: {proxy_path.name} is empty or missing.")
        return False

    proxy_meta = probe_media(proxy_path)
    if not proxy_meta:
        return False

    frame_diff = abs(source_meta["frame_count"] - proxy_meta["frame_count"])
    if frame_diff > 1:
        logging.warning(
            f"Frame mismatch on {proxy_path.name}: "
            f"Source={source_meta['frame_count']}, Proxy={proxy_meta['frame_count']}"
        )
        return False

    logging.info(
        f"VERIFIED | {proxy_path.name} | "
        f"{proxy_meta['width']}x{proxy_meta['height']} @ {proxy_meta['fps']}fps | "
        f"Frames: {proxy_meta['frame_count']}"
    )
    return True


def main():
    parser = argparse.ArgumentParser(description="Batch FFmpeg Editing Proxy Generator")
    parser.add_argument("input_dir", type=Path, help="Directory containing raw camera files")
    parser.add_argument(
        "-o", "--output_dir", type=Path, default=None,
        help="Destination folder for proxies (defaults to <input_dir>/Proxies)"
    )
    parser.add_argument(
        "-c", "--codec", choices=["h264", "prores"], default="h264",
        help="Proxy codec: 'h264' (.mp4) or 'prores' (.mov)"
    )
    parser.add_argument("--crf", type=int, default=23, help="H.264 CRF quality (default: 23)")
    parser.add_argument("--burn-name", action="store_true", help="Burn source filename overlay")
    args = parser.parse_args()

    if not args.input_dir.exists():
        logging.error(f"Input directory not found: {args.input_dir}")
        sys.exit(1)

    output_dir = args.output_dir or (args.input_dir / "Proxies")
    ext = ".mov" if args.codec == "prores" else ".mp4"

    files = [
        f for f in sorted(args.input_dir.rglob("*"))
        if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS and "Proxies" not in f.parts
    ]

    if not files:
        logging.warning("No matching video files found.")
        sys.exit(0)

    logging.info(f"Found {len(files)} source clips. Generating {args.codec.upper()} proxies...")

    passed, failed = 0, 0
    for src in files:
        rel_path = src.relative_to(args.input_dir)
        dst = (output_dir / rel_path).with_name(f"{src.stem}_Proxy{ext}")

        meta = probe_media(src)
        if not meta:
            failed += 1
            continue

        logging.info(
            f"Processing {src.name} ({meta['width']}x{meta['height']} {meta['codec']} @ {meta['fps']}fps)..."
        )
        if generate_proxy(src, dst, meta, codec=args.codec, crf=args.crf, burn_filename=args.burn_name):
            if verify_proxy(meta, dst):
                passed += 1
            else:
                failed += 1
        else:
            failed += 1

    logging.info(f"Batch Complete — Passed: {passed} | Failed: {failed}")


if __name__ == "__main__":
    main()
