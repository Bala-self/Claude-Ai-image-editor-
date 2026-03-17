"""
download_models.py
------------------
Download the free, open-source colorization model weights from
the official sources (Berkeley + GitHub). Run this once before
starting the backend.

Usage:
    python backend/models/download_models.py
"""

import os
import sys
import urllib.request
import urllib.error

MODEL_DIR = os.path.dirname(os.path.abspath(__file__))

MODELS = {
    "colorization_deploy_v2.prototxt": (
        "https://raw.githubusercontent.com/richzhang/colorization/"
        "caffe/colorization/models/colorization_deploy_v2.prototxt"
    ),
    "colorization_release_v2.caffemodel": (
        "https://eecs.berkeley.edu/~rich.zhang/projects/2016_colorization/"
        "files/demo_v2/colorization_release_v2.caffemodel"
    ),
    "pts_in_hull.npy": (
        "https://github.com/richzhang/colorization/raw/caffe/"
        "colorization/resources/pts_in_hull.npy"
    ),
}


def human_size(b: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if b < 1024:
            return f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} GB"


def download(name: str, url: str):
    path = os.path.join(MODEL_DIR, name)
    if os.path.exists(path):
        size = os.path.getsize(path)
        print(f"  ✓ {name} already downloaded ({human_size(size)})")
        return

    print(f"  ↓ Downloading {name} …", end="", flush=True)
    try:
        def progress(block_num, block_size, total_size):
            downloaded = block_num * block_size
            if total_size > 0:
                pct = min(100, downloaded / total_size * 100)
                bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
                print(f"\r  ↓ {name}  [{bar}]  {pct:5.1f}%  ({human_size(downloaded)})", end="", flush=True)

        urllib.request.urlretrieve(url, path, reporthook=progress)
        size = os.path.getsize(path)
        print(f"\r  ✓ {name} saved  ({human_size(size)})                              ")
    except urllib.error.URLError as e:
        print(f"\n  ✗ Failed: {e}")
        print(f"    You can manually download from:\n    {url}")
        if os.path.exists(path):
            os.remove(path)


if __name__ == "__main__":
    print("\n🎨  PixelForge AI — Model Downloader")
    print("─" * 50)
    os.makedirs(MODEL_DIR, exist_ok=True)
    for name, url in MODELS.items():
        download(name, url)
    print("\n✅  All models ready. You can now start the backend.\n")
