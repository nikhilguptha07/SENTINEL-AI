"""
SENTINEL AI — Master Blender 4.2 Asset Build Orchestrator.
Builds all 11 editable `.blend` source files (stored on D drive), compressed `.glb` exports
into `frontend/public/models/`, and optional EEVEE Next PNG verification previews.

Usage:
  D:\\Tools\\blender-4.2.9\\blender.exe --background --python build_all_assets.py -- ^
    --blend-dir D:\\sentinel_ai_blender_assets\\blend ^
    --export-dir ..\\public\\models ^
    --preview-dir D:\\sentinel_ai_blender_assets\\renders
"""

from __future__ import annotations

import argparse
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    import bpy  # type: ignore[import-not-found]
except ImportError:
    bpy = None


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Build all SENTINEL AI Blender .blend and .glb assets.")
    parser.add_argument("--blend-dir", default=r"D:\sentinel_ai_blender_assets\blend")
    parser.add_argument("--export-dir", default=os.path.abspath(os.path.join(SCRIPT_DIR, "..", "public", "models")))
    parser.add_argument("--preview-dir", default="")
    return parser.parse_args(argv)


def main() -> int:
    if bpy is None:
        sys.stderr.write(
            "ERROR: Blender `bpy` Python module not found. Run via Blender CLI:\n"
            "  blender --background --python build_all_assets.py\n"
        )
        return 1

    args = parse_args()
    preview_dir = args.preview_dir or None
    from assets_hero_story import build_digital_investigation, build_hero_workstation
    from assets_logo_gateway_memory import (
        build_hindsight_memory,
        build_secure_gateway,
        build_sentinel_logo_shield,
    )
    from assets_simulations import build_all_simulation_assets

    build_hero_workstation(args.blend_dir, args.export_dir, preview_dir)
    build_digital_investigation(args.blend_dir, args.export_dir, preview_dir)
    build_sentinel_logo_shield(args.blend_dir, args.export_dir, preview_dir)
    build_secure_gateway(args.blend_dir, args.export_dir, preview_dir)
    build_hindsight_memory(args.blend_dir, args.export_dir, preview_dir)
    build_all_simulation_assets(args.blend_dir, args.export_dir, preview_dir)
    print(f"Generated 11 SENTINEL AI .blend files in {args.blend_dir} and .glb exports in {args.export_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
