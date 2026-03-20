#!/usr/bin/env python3
"""Run all DawnLike tile generation scripts in sequence."""

import os
import sys
import subprocess
from pathlib import Path


def find_project_root():
    current_dir = Path.cwd()
    for path in [current_dir] + list(current_dir.parents):
        if (path / "project.godot").exists():
            return path
    return current_dir


def main():
    project_root = find_project_root()
    os.chdir(project_root)

    art_dir = Path("art/DawnLike")
    if not art_dir.exists():
        print(f"Error: {art_dir} not found.")
        print("Run: python3 scripts/art/download_dawnlike.py")
        sys.exit(1)

    scripts_dir = Path("scripts/art")
    scripts = [
        ("gen_world.py", "World tiles"),
        ("gen_outdoor.py", "Outdoor tiles"),
        ("gen_characters.py", "Character tiles"),
        ("gen_items.py", "Item sprites"),
        ("gen_indoor.py", "Indoor tiles (optional)"),
        ("gen_terrain_atlas.py", "Terrain atlas mapping"),
    ]

    for script_name, description in scripts:
        script_path = scripts_dir / script_name
        if not script_path.exists():
            print(f"Skipping {description}: {script_path} not found")
            continue

        print(f"\n{'=' * 60}")
        print(f"  {description}: {script_name}")
        print(f"{'=' * 60}\n")

        result = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(project_root),
        )
        if result.returncode != 0:
            # gen_indoor may fail if IndoorRPG not present; that's OK
            if script_name == "gen_indoor.py":
                print(f"  (IndoorRPG not available, skipping)")
            else:
                print(f"Error running {script_name} (exit code {result.returncode})")
                sys.exit(1)

    print(f"\n{'=' * 60}")
    print("All generation complete!")
    print(f"Output: {Path('assets/generated').absolute()}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
