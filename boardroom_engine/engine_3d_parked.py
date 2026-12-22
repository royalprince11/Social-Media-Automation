"""Isolated 3D Explainer Engine Registry (Professor of How Style — Strictly Parked).

All existing 3D pipelines (Blender, Manim, Three.js/R3F, Kaggle Wan3D/LTX, Modal)
are wired here cleanly so they stay 100% isolated from the Editorial Real-Media Engine.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent

PARKED_3D_COMPONENTS: List[Dict[str, str]] = [
    {"id": "blender_3d", "label": "Blender 3D Cutaway & Diorama Engine", "path": "engines/blender_3d", "role": "3D Cutaways & PBR Dioramas"},
    {"id": "blender_studio", "label": "Blender Studio Pipeline", "path": "engines/blender_studio", "role": "Scene Assembly & Camera Rigs"},
    {"id": "manim_studio", "label": "Manim Math & Diagram Engine", "path": "engines/manim_studio", "role": "Technical 2D/3D Scientific Diagrams"},
    {"id": "v3_studio_3d", "label": "V3 3D Explainer Studio (Blender + Three.js + Wan)", "path": "v3_studio", "role": "Professor-of-How Style 3D Orchestrator"},
    {"id": "r3f_stage", "label": "Remotion React-Three-Fiber 3D Stage", "path": "engines/remotion_studio/src/v3/R3F3DStage.tsx", "role": "WebGL 3D Compositor"},
    {"id": "kaggle_wan3d", "label": "Kaggle GPU Wan2.2 / LTX 3D Worker", "path": "kaggle_wan3d_worker", "role": "Cloud GPU 3D Motion Generation"},
    {"id": "modal_wan3d", "label": "Modal Cloud 3D Worker", "path": "modal_wan3d_worker", "role": "Serverless 3D Render Worker"},
]


def get_parked_3d_manifest() -> Dict[str, Any]:
    modules = []
    for item in PARKED_3D_COMPONENTS:
        p = ROOT_DIR / item["path"]
        exists = p.exists()
        file_count = sum(1 for _ in p.rglob("*") if _.is_file()) if p.is_dir() else (1 if p.is_file() else 0)
        modules.append({**item, "exists": exists, "files": file_count})
    return {
        "section": "3d_explainer",
        "niche_style": "Professor of How (3D Visual Explainer)",
        "status": "ISOLATED_AND_PARKED",
        "mixed_with_editorial": False,
        "modules": modules,
        "total_existing_modules": sum(1 for m in modules if m["exists"]),
    }