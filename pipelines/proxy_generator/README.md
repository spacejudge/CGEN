# FFmpeg Proxy Generator

Batch-generate 720p editing proxies from camera footage and verify each proxy's
frame count against its source. H.264 proxies are written as `.mp4` files;
ProRes Proxy files are written as `.mov` files. The source aspect ratio and
audio stream are preserved.

## Requirements

- Python 3.8+
- FFmpeg and `ffprobe` available on `PATH`
- For H.264 output, an FFmpeg build with `libx264`
- For filename overlays, an FFmpeg build with `drawtext` support

## Usage

```bash
python3 pipelines/proxy_generator/proxy_generator.py /path/to/footage
```

By default, H.264 proxies are written to `/path/to/footage/Proxies`, retaining
the source directory structure. Options:

```text
-o, --output_dir PATH   Choose a destination directory
-c, --codec CODEC       Choose h264 (default) or prores
--crf N                 Set H.264 quality (default: 23)
--burn-name             Burn the source filename into each proxy
```

For example, to create ProRes proxies with filename overlays:

```bash
python3 pipelines/proxy_generator/proxy_generator.py \
  /path/to/footage --codec prores --burn-name
```

The script reports the number of clips that passed frame-count verification.
The verifier allows a difference of at most one frame.

## Tests

Install pytest, then run the unit tests from the repository root:

```bash
python3 -m pytest pipelines/proxy_generator/test_proxy_generator.py
```
