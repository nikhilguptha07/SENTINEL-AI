"""
SENTINEL AI — Titanium Intelligence Blender 4.2 Production Materials & Export Pipeline.
Obsidian graphite (#101114 / #202228 / #292C33), brushed titanium (#B8BEC9), primary indigo
(#818CF8 / #4F46E5), and strictly scoped semantic status colors (#FF5964 critical, #22C55E resolved).
"""

from __future__ import annotations

import math
import os
import random
from typing import Iterable, Tuple

try:
    import bpy  # type: ignore[import-not-found]
    import mathutils  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    bpy = None
    mathutils = None

SEED = 20260401


def seeded_rng(offset: int = 0) -> random.Random:
    return random.Random(SEED + offset)


def reset_scene(fps: int = 24, frame_end: int = 120) -> None:
    if bpy is None:
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = frame_end
    if scene.world is None:
        scene.world = bpy.data.worlds.new("SentinelTitaniumWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.012, 0.013, 0.018, 1.0)
        bg.inputs["Strength"].default_value = 0.68


def make_pbr_material(
    name: str,
    base_color: Tuple[float, float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.4,
    emission_color: Tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    coat_weight: float = 0.0,
):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat_weight
        if emission_color is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission_color
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def create_palette_materials() -> dict:
    teal_indigo = make_pbr_material(
        "SentinelIndigoAccent",
        (0.29, 0.33, 0.88, 1.0),
        metallic=0.42,
        roughness=0.22,
        emission_color=(0.506, 0.549, 0.973, 1.0),
        emission_strength=1.28,
    )
    return {
        "studio_wall": make_pbr_material("SentinelStudioWall", (0.018, 0.020, 0.026, 1.0), metallic=0.10, roughness=0.78),
        "floor_slate": make_pbr_material("SentinelFloorSlate", (0.024, 0.026, 0.033, 1.0), metallic=0.14, roughness=0.58),
        "desk_walnut": make_pbr_material("SentinelDeskWalnut", (0.058, 0.044, 0.036, 1.0), metallic=0.05, roughness=0.40, coat_weight=0.20),
        "desk_pad": make_pbr_material("SentinelDeskPad", (0.026, 0.028, 0.035, 1.0), metallic=0.02, roughness=0.78),
        "obsidian": make_pbr_material("SentinelObsidian", (0.022, 0.024, 0.030, 1.0), metallic=0.32, roughness=0.48),
        "gunmetal": make_pbr_material("SentinelGunmetal", (0.11, 0.12, 0.15, 1.0), metallic=0.88, roughness=0.28),
        "anodized_laptop": make_pbr_material("AnodizedLaptop", (0.19, 0.21, 0.24, 1.0), metallic=0.92, roughness=0.24),
        "keycap_matte": make_pbr_material("KeycapMatte", (0.016, 0.018, 0.024, 1.0), metallic=0.0, roughness=0.62),
        "trackpad_glass": make_pbr_material("TrackpadGlass", (0.08, 0.09, 0.12, 1.0), metallic=0.4, roughness=0.15, coat_weight=0.6),
        "titanium": make_pbr_material("SentinelBrushedTitanium", (0.72, 0.75, 0.79, 1.0), metallic=0.94, roughness=0.22),
        # Semantic threat alert ONLY (Coral Crimson #FF5964 — never used as primary brand accent)
        "crimson": make_pbr_material(
            "SentinelSemanticAlert",
            (0.88, 0.16, 0.22, 1.0),
            metallic=0.35,
            roughness=0.26,
            emission_color=(1.0, 0.26, 0.31, 1.0),
            emission_strength=1.20,
        ),
        # Primary Brand Accent — Titanium Indigo (#818CF8 / #4F46E5) (kept under 'teal' key too for compatibility)
        "teal": teal_indigo,
        "indigo": teal_indigo,
        "emerald": make_pbr_material(
            "SentinelSemanticResolved",
            (0.14, 0.70, 0.42, 1.0),
            metallic=0.35,
            roughness=0.24,
            emission_color=(0.20, 0.82, 0.50, 1.0),
            emission_strength=1.18,
        ),
        # Cool Titanium-Slate telemetry accent (#7BA7F7)
        "cyan_led": make_pbr_material(
            "SentinelTelemetryBlue",
            (0.32, 0.48, 0.86, 1.0),
            metallic=0.35,
            roughness=0.22,
            emission_color=(0.48, 0.62, 0.96, 1.0),
            emission_strength=1.22,
        ),
        "amber": make_pbr_material(
            "SentinelHighAmber",
            (0.75, 0.42, 0.12, 1.0),
            metallic=0.4,
            roughness=0.25,
            emission_color=(0.92, 0.54, 0.18, 1.0),
            emission_strength=1.20,
        ),
        "warm_ceramic": make_pbr_material("SentinelCeramic", (0.21, 0.22, 0.25, 1.0), metallic=0.05, roughness=0.32, coat_weight=0.45),
    }


def add_bevel(obj, width: float = 0.006, segments: int = 3) -> None:
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(30)


def assign_material(obj, mat) -> None:
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def add_studio_lighting(target=(0.0, -0.45, 0.85), rim_color=(0.506, 0.549, 0.973)) -> None:
    """Restrained architectural studio key, neutral fill, and Titanium/Indigo rim separation."""
    lights = [
        ("KeyLight", "AREA", (1.6, -1.7, 2.45), 115.0, (1.0, 0.97, 0.94), 1.65),
        ("RimLight", "AREA", (-1.8, 0.85, 1.95), 40.0, rim_color, 1.3),
        ("FillLight", "AREA", (-1.9, -1.6, 1.6), 44.0, (0.72, 0.78, 0.96), 2.1),
        ("BackSoftLight", "AREA", (0.0, -1.35, 1.35), 24.0, (0.64, 0.69, 0.94), 1.2),
    ]
    for name, ltype, loc, energy, color, size in lights:
        ldata = bpy.data.lights.new(name=name, type=ltype)
        ldata.energy = energy
        ldata.color = color
        if ltype == "AREA":
            ldata.size = size
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        direction = mathutils.Vector(target) - mathutils.Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(lobj)


def aim_bone_world(arm_obj, bone_name: str, target_world_dir: Tuple[float, float, float], roll_deg: float = 0.0) -> None:
    bpy.context.view_layer.update()
    pb = arm_obj.pose.bones.get(bone_name)
    if pb is None:
        return
    desired = mathutils.Vector(target_world_dir).normalized()
    arm_mat3 = arm_obj.matrix_world.to_3x3()
    cur_vec = (arm_mat3 @ (pb.tail - pb.head)).normalized()
    if cur_vec.length < 1e-6:
        return
    rot_world = cur_vec.rotation_difference(desired)
    new_pose_world = arm_obj.matrix_world @ pb.matrix
    rot_4 = rot_world.to_matrix().to_4x4()
    pivot = new_pose_world.translation.copy()
    shifted = mathutils.Matrix.Translation(pivot) @ rot_4 @ mathutils.Matrix.Translation(-pivot) @ new_pose_world
    if abs(roll_deg) > 1e-3:
        axis_roll = mathutils.Matrix.Rotation(math.radians(roll_deg), 4, desired)
        shifted = mathutils.Matrix.Translation(pivot) @ axis_roll @ mathutils.Matrix.Translation(-pivot) @ shifted
    pb.matrix = arm_obj.matrix_world.inverted() @ shifted
    bpy.context.view_layer.update()


def keyframe_bones(arm_obj, bone_names: Iterable[str], frame: int) -> None:
    for name in bone_names:
        pb = arm_obj.pose.bones.get(name)
        if pb is None:
            continue
        pb.keyframe_insert(data_path="location", frame=frame)
        if pb.rotation_mode == "QUATERNION":
            pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        else:
            pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def render_preview_png(
    output_png: str,
    cam_loc: Tuple[float, float, float],
    look_at: Tuple[float, float, float],
    frame: int = 1,
    lens_mm: float = 42.0,
) -> None:
    os.makedirs(os.path.dirname(output_png), exist_ok=True)
    scene = bpy.context.scene
    scene.frame_set(frame)
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.abspath(output_png)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = lens_mm
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = cam_loc
    direction = mathutils.Vector(look_at) - mathutils.Vector(cam_loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data)


def save_blend_and_glb(asset_name: str, blend_dir: str, export_dir: str) -> Tuple[str, str]:
    os.makedirs(blend_dir, exist_ok=True)
    os.makedirs(export_dir, exist_ok=True)

    for obj in list(bpy.data.objects):
        if obj.name.startswith("PreviewCam"):
            bpy.data.objects.remove(obj, do_unlink=True)

    blend_path = os.path.join(blend_dir, f"{asset_name}.blend")
    glb_path = os.path.join(export_dir, f"{asset_name}.glb")

    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(blend_path))

    max_tex = 1024 if asset_name == "hero_workstation" else 512
    for img in bpy.data.images:
        try:
            w, h = img.size[0], img.size[1]
            if w > max_tex or h > max_tex:
                _ = len(img.pixels)
                img.scale(min(max_tex, w), min(max_tex, h))
        except Exception:
            pass

    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(glb_path),
        export_format="GLB",
        export_animations=True,
        export_apply=False,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_jpeg_quality=80,
    )
    return blend_path, glb_path
