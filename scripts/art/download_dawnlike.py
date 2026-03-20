#!/usr/bin/env python3
"""Download and extract the DawnLike 16x16 tileset from OpenGameArt.org."""

import os
import sys
import zipfile
import urllib.request
from pathlib import Path


# DawnLike v1.81 direct download from OpenGameArt
DAWNLIKE_URL = "https://opengameart.org/sites/default/files/DawnLike_3.zip"
EXPECTED_SUBDIRS = ["Objects", "Characters", "Items", "GUI"]


def find_project_root():
    """Find the project root directory by looking for project.godot file."""
    current_dir = Path.cwd()
    for path in [current_dir] + list(current_dir.parents):
        if (path / "project.godot").exists():
            return path
    print("Warning: Could not find project.godot. Using current directory.")
    return current_dir


def main():
    project_root = find_project_root()
    os.chdir(project_root)
    print(f"Project root: {project_root}")

    art_dir = Path("art/DawnLike")

    # Check if already downloaded
    if art_dir.exists() and all((art_dir / d).exists() for d in EXPECTED_SUBDIRS):
        print(f"DawnLike already exists at {art_dir} with all expected subdirectories.")
        print("Delete it first if you want to re-download.")
        return

    # Download
    zip_path = Path("art/DawnLike.zip")
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Downloading DawnLike from {DAWNLIKE_URL} ...")
    try:
        urllib.request.urlretrieve(DAWNLIKE_URL, zip_path)
    except Exception as e:
        print(f"Download failed: {e}")
        print()
        print("If automatic download fails, manually download DawnLike from:")
        print("  https://opengameart.org/content/dawnlike-16x16-universal-rogue-like-tileset-v181")
        print(f"Extract it to: {art_dir.absolute()}")
        sys.exit(1)

    print(f"Downloaded to {zip_path} ({zip_path.stat().st_size / 1024:.0f} KB)")

    # Extract into a temp location first, then move to art/DawnLike/
    import tempfile
    print("Extracting...")
    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmpdir)

        tmp = Path(tmpdir)
        # Check if files extracted into a subdirectory or directly
        subdirs = [d for d in tmp.iterdir() if d.is_dir()]
        has_expected = any((tmp / sub).exists() for sub in EXPECTED_SUBDIRS)

        if has_expected:
            # Files are directly in tmpdir — move everything to art/DawnLike/
            art_dir.mkdir(parents=True, exist_ok=True)
            for item in tmp.iterdir():
                dest = art_dir / item.name
                if item.is_dir():
                    import shutil
                    shutil.copytree(str(item), str(dest), dirs_exist_ok=True)
                else:
                    import shutil
                    shutil.copy2(str(item), str(dest))
            print(f"Moved extracted files to {art_dir}")
        else:
            # Look for a subdirectory that contains the expected dirs
            found = False
            for candidate in subdirs:
                if any((candidate / sub).exists() for sub in EXPECTED_SUBDIRS):
                    import shutil
                    shutil.copytree(str(candidate), str(art_dir), dirs_exist_ok=True)
                    print(f"Moved {candidate.name} -> {art_dir}")
                    found = True
                    break
            if not found:
                print("Warning: Could not find DawnLike content in extracted files.")
                print("You may need to manually arrange files into art/DawnLike/")
                sys.exit(1)

    # Verify
    missing = [d for d in EXPECTED_SUBDIRS if not (art_dir / d).exists()]
    if missing:
        print(f"Warning: Missing expected subdirectories: {missing}")
        print("Available directories:")
        for d in sorted(art_dir.iterdir()):
            if d.is_dir():
                print(f"  {d.name}/")
    else:
        print(f"DawnLike extracted successfully to {art_dir}")
        print(f"  Subdirectories: {', '.join(EXPECTED_SUBDIRS)}")

    # Clean up zip
    zip_path.unlink()
    print("Cleaned up zip file.")


if __name__ == "__main__":
    main()
