"""
SENTINEL AI — Blender 4.2 Production Opening Narrative Film Builder (`hero_narrative_v3.blend`).
Combines:
  - Realistic MIT rigged adult engineer (`ValidOperator_unpacked.glb`) seated at walnut/titanium desk
  - Poly Haven CC0 articulated desk lamp (`desk_lamp_arm_01_1k.gltf`)
  - Exact 16:9 CNC aluminum laptop driven by 300 deterministic 1280x720 Titanium screen frames
  - Continuous over-the-shoulder -> trackpad click -> uninterrupted camera dolly INTO the laptop display
  - Encodes `public/media/sentinel-story-v3.mp4` + `public/media/sentinel-story-poster.png` via FFmpeg
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    import bpy  # type: ignore[import-not-found]
    import mathutils  # type: ignore[import-not-found]
except ImportError:
    bpy = None
    mathutils = None

from assets_hero_story import (
    _build_ergonomic_chair,
    _build_workstation_laptop,
    _smooth_object,
    _strip_morph_targets_and_teeth,
)
from common_materials import (
    add_bevel,
    add_studio_lighting,
    aim_bone_world,
    assign_material,
    create_palette_materials,
    keyframe_bones,
    reset_scene,
)

VENDOR_DIR = r"D:\sentinel_ai_blender_assets\vendor"
FFMPEG_EXE = r"C:\Users\nikhi\AppData\Local\ms-playwright\ffmpeg-1013\ffmpeg-win64.exe"


def _ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def _pose_narrative_operator(arm_obj) -> None:
    """24fps narrative poses aligned cleanly to 12.5s storyboard (click @ f72, recoil @ f104)."""
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    hips_pb = arm_obj.pose.bones.get("Hips")
    hips_rest = (arm_obj.matrix_world @ hips_pb.head.copy()) if hips_pb else (0.0, 0.24, -2.63)
    arm_obj.location = (
        0.0 - hips_rest[0],
        0.16 - hips_rest[1],
        0.565 - hips_rest[2],
    )
    bpy.context.view_layer.update()

    aim_bone_world(arm_obj, "LeftUpLeg", (0.08, -0.96, 0.14))
    aim_bone_world(arm_obj, "LeftLeg", (0.02, -0.14, -0.99))
    aim_bone_world(arm_obj, "RightUpLeg", (-0.08, -0.96, 0.14))
    aim_bone_world(arm_obj, "RightLeg", (-0.02, -0.14, -0.99))

    for side in ("Left", "Right"):
        for finger in ("Index", "Middle", "Ring", "Pinky"):
            for seg in ("1", "2"):
                pb = arm_obj.pose.bones.get(f"{side}Hand{finger}{seg}")
                if pb:
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler = (0.0, 0.0, math.radians(-20 if side == "Left" else 20))

    anim_bones = [
        "Hips",
        "Spine",
        "Spine1",
        "Spine2",
        "Neck",
        "Head",
        "LeftUpLeg",
        "LeftLeg",
        "RightUpLeg",
        "RightLeg",
        "LeftShoulder",
        "LeftArm",
        "LeftForeArm",
        "LeftHand",
        "RightShoulder",
        "RightArm",
        "RightForeArm",
        "RightHand",
        "RightHandIndex1",
        "RightHandIndex2",
    ]

    def set_pose(
        frame: int,
        spine_lean_fwd: float,
        head_yaw: float,
        head_pitch_extra: float,
        left_forearm_dir: tuple,
        right_arm_dir: tuple,
        right_forearm_dir: tuple,
        right_hand_dir: tuple,
        index_curl_deg: float,
    ) -> None:
        bpy.context.scene.frame_set(frame)
        aim_bone_world(arm_obj, "Spine", (0.0, -spine_lean_fwd, 1.0))
        aim_bone_world(arm_obj, "Spine1", (0.0, -spine_lean_fwd * 1.1, 1.0))
        aim_bone_world(arm_obj, "Spine2", (0.0, -spine_lean_fwd * 0.9, 1.0))
        aim_bone_world(arm_obj, "Neck", (head_yaw * 0.4, -0.16 - spine_lean_fwd * 0.5, 0.98))
        aim_bone_world(arm_obj, "Head", (head_yaw, -0.22 + head_pitch_extra, 0.94))

        aim_bone_world(arm_obj, "LeftArm", (0.18, -0.58, -0.78))
        aim_bone_world(arm_obj, "LeftForeArm", left_forearm_dir)
        aim_bone_world(arm_obj, "LeftHand", (-0.12, -0.96, -0.22))

        aim_bone_world(arm_obj, "RightArm", right_arm_dir)
        aim_bone_world(arm_obj, "RightForeArm", right_forearm_dir)
        aim_bone_world(arm_obj, "RightHand", right_hand_dir)

        idx1 = arm_obj.pose.bones.get("RightHandIndex1")
        if idx1:
            idx1.rotation_mode = "XYZ"
            idx1.rotation_euler = (0.0, 0.0, math.radians(index_curl_deg))
        keyframe_bones(arm_obj, anim_bones, frame)

    set_pose(1, 0.06, 0.0, -0.04, (-0.38, -0.92, -0.02), (-0.28, -0.44, -0.85), (0.38, -0.92, -0.02), (0.12, -0.94, -0.24), 18.0)
    set_pose(26, 0.08, -0.02, -0.05, (-0.36, -0.93, 0.02), (-0.26, -0.46, -0.84), (0.35, -0.94, 0.02), (0.10, -0.95, -0.18), 24.0)
    set_pose(54, 0.13, -0.08, 0.0, (-0.38, -0.92, -0.02), (-0.21, -0.52, -0.83), (0.24, -0.97, 0.03), (0.04, -0.96, -0.14), 12.0)
    set_pose(72, 0.15, -0.09, 0.0, (-0.38, -0.92, -0.02), (-0.18, -0.54, -0.82), (0.20, -0.98, -0.04), (0.02, -0.94, -0.26), 42.0)
    set_pose(84, 0.12, -0.05, 0.04, (-0.38, -0.92, -0.02), (-0.22, -0.50, -0.84), (0.24, -0.96, 0.06), (0.06, -0.95, -0.10), 15.0)
    set_pose(108, -0.03, 0.05, 0.07, (-0.42, -0.88, 0.05), (-0.34, -0.35, -0.87), (0.36, -0.91, 0.10), (0.14, -0.96, -0.08), 18.0)
    set_pose(185, 0.02, 0.02, 0.02, (-0.39, -0.91, 0.01), (-0.31, -0.41, -0.86), (0.36, -0.92, 0.04), (0.12, -0.96, -0.16), 20.0)

    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "NarrativeOperatorAction"
    bpy.ops.object.mode_set(mode="OBJECT")


def _setup_dynamic_screen_material(screen_obj, first_frame_png: str) -> None:
    mat = bpy.data.materials.new(name="LaptopScreenVideoMat")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Specular IOR Level"].default_value = 0.03
    bsdf.inputs["Base Color"].default_value = (0.008, 0.009, 0.012, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 1.04

    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(os.path.abspath(first_frame_png))
    img.source = "SEQUENCE"
    tex.image = img
    tex.image_user.frame_duration = 300
    tex.image_user.frame_start = 1
    tex.image_user.frame_offset = 0
    tex.image_user.use_auto_refresh = True
    tex.extension = "EXTEND"

    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    assign_material(screen_obj, mat)


def build_and_render(screen_dir: str, blend_dir: str, render_dir: str, video_out: str, poster_out: str, quick_check: bool = False) -> None:
    first_png = os.path.join(screen_dir, "scr_0001.png")
    if not os.path.exists(first_png):
        raise FileNotFoundError(f"Missing pre-rendered story screens in {screen_dir}")

    reset_scene(fps=24, frame_end=184)
    mats = create_palette_materials()
    add_studio_lighting(target=(0.0, -0.36, 0.88), rim_color=(0.506, 0.549, 0.973))

    # Subtle localized screen bounce light (Indigo normal -> Coral alert f74..132 -> Indigo investigation)
    bounce_data = bpy.data.lights.new(name="ScreenBounceLight", type="AREA")
    bounce_data.size = 0.42
    bounce_obj = bpy.data.objects.new(name="ScreenBounceLight", object_data=bounce_data)
    bounce_obj.location = (0.0, -0.45, 0.92)
    bounce_obj.rotation_euler = (math.radians(-70), 0, 0)
    bpy.context.collection.objects.link(bounce_obj)

    for f, col, energy in (
        (1, (0.52, 0.58, 0.98), 4.5),
        (72, (0.52, 0.58, 0.98), 4.5),
        (76, (1.0, 0.28, 0.34), 7.5),
        (130, (1.0, 0.28, 0.34), 6.2),
        (138, (0.50, 0.56, 0.98), 5.0),
    ):
        bpy.context.scene.frame_set(f)
        bounce_data.color = col
        bounce_data.energy = energy
        bounce_data.keyframe_insert(data_path="color", frame=f)
        bounce_data.keyframe_insert(data_path="energy", frame=f)

    # Acoustic architectural room
    bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0.0, -0.2, 0.0))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    assign_material(floor, mats["floor_slate"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -1.65, 1.4))
    back_wall = bpy.context.active_object
    back_wall.name = "StudioAcousticWall"
    back_wall.scale = (6.4, 0.08, 2.8)
    bpy.ops.object.transform_apply(scale=True)
    assign_material(back_wall, mats["studio_wall"])

    for idx in range(-8, 9):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(idx * 0.28, -1.59, 1.4))
        slat = bpy.context.active_object
        slat.name = f"WallAcousticSlat_{idx+8:02d}"
        slat.scale = (0.045, 0.04, 2.65)
        bpy.ops.object.transform_apply(scale=True)
        assign_material(slat, mats["gunmetal"] if idx % 3 == 0 else mats["obsidian"])

    # Desk + Mat + Mug + Mouse + Poly Haven CC0 Lamp
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.48, 0.725))
    desk_top = bpy.context.active_object
    desk_top.name = "WorkstationDeskTop"
    desk_top.scale = (1.68, 0.82, 0.035)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(desk_top, 0.008, 3)
    assign_material(desk_top, mats["desk_walnut"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.40, 0.744))
    pad = bpy.context.active_object
    pad.name = "DeskLeatherMat"
    pad.scale = (0.94, 0.46, 0.004)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(pad, 0.002, 2)
    assign_material(pad, mats["desk_pad"])

    bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.040, depth=0.092, location=(0.35, -0.44, 0.79))
    mug = bpy.context.active_object
    mug.name = "EspressoCup"
    add_bevel(mug, 0.004, 2)
    _smooth_object(mug)
    assign_material(mug, mats["warm_ceramic"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.31, -0.38, 0.755))
    mouse = bpy.context.active_object
    mouse.name = "ErgonomicMouse"
    mouse.scale = (0.062, 0.108, 0.028)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(mouse, 0.012, 3)
    _smooth_object(mouse)
    assign_material(mouse, mats["gunmetal"])

    lamp_gltf = os.path.join(VENDOR_DIR, "desk_lamp_arm_01", "desk_lamp_arm_01_1k.gltf")
    if os.path.exists(lamp_gltf):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=lamp_gltf)
        for obj in set(bpy.data.objects) - before:
            obj.location.x += -0.62
            obj.location.y += -0.64
            obj.location.z += 0.742
            obj.rotation_euler.z += math.radians(-38)

    _build_ergonomic_chair(mats, origin=(0.0, 0.14, 0.0))
    _build_workstation_laptop(mats, origin=(0.0, -0.40, 0.744))

    # Connect live video sequence texture to LaptopDisplayMesh!
    screen_obj = bpy.data.objects.get("LaptopDisplayMesh")
    _setup_dynamic_screen_material(screen_obj, first_png)

    # Realistic MIT rigged adult operator
    valid_glb = os.path.join(VENDOR_DIR, "ValidOperator_unpacked.glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=valid_glb)
    arm_obj = next((obj for obj in (set(bpy.data.objects) - before) if obj.type == "ARMATURE"), None)
    _strip_morph_targets_and_teeth()
    if arm_obj is not None:
        _pose_narrative_operator(arm_obj)

    # Exact screen center & normal from LaptopDisplayMesh world matrix for pixel-aligned camera dolly!
    bpy.context.view_layer.update()
    corners_world = [screen_obj.matrix_world @ v.co for v in screen_obj.data.vertices]
    screen_center = sum(corners_world, mathutils.Vector((0, 0, 0))) / len(corners_world)
    screen_normal = (screen_obj.matrix_world.to_3x3() @ mathutils.Vector((0.0, 1.0, 0.0))).normalized()
    screen_up = (screen_obj.matrix_world.to_3x3() @ mathutils.Vector((0.0, 0.0, 1.0))).normalized()

    # For lens=45mm on 36mm sensor width, screen width 0.392m fills 100% width at d = 0.490m!
    cam_data = bpy.data.cameras.new("StoryCam")
    cam_data.lens = 45.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.05
    cam_obj = bpy.data.objects.new("StoryCam", cam_data)
    cam_obj.rotation_mode = "QUATERNION"
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    d_fit = ((0.392 * 0.5) / (18.0 / 45.0)) * 0.96
    cam_enter_loc = screen_center + screen_normal * d_fit

    # Exact camera orientation aligned cleanly to screen normal & up at screen entry
    z_axis_back = screen_normal.normalized()
    x_axis_right = screen_up.cross(z_axis_back).normalized()
    y_axis_up = z_axis_back.cross(x_axis_right).normalized()
    rot_enter = mathutils.Matrix((x_axis_right, y_axis_up, z_axis_back)).transposed().to_quaternion()

    def look_quat(from_pos: mathutils.Vector, target_pos: mathutils.Vector) -> mathutils.Quaternion:
        direction = (target_pos - from_pos).normalized()
        return direction.to_track_quat("-Z", "Y")

    # Keyframed continuous path: OTS establish with head/shoulder profile & full display -> push -> seamless screen entry
    waypoints = [
        (1, mathutils.Vector((-0.58, 0.56, 1.36)), look_quat(mathutils.Vector((-0.58, 0.56, 1.36)), screen_center + mathutils.Vector((-0.02, 0.02, -0.01)))),
        (52, mathutils.Vector((-0.49, 0.43, 1.29)), look_quat(mathutils.Vector((-0.49, 0.43, 1.29)), screen_center + mathutils.Vector((-0.01, 0.01, -0.01)))),
        (124, mathutils.Vector((-0.24, 0.14, 1.14)), look_quat(mathutils.Vector((-0.24, 0.14, 1.14)), screen_center)),
        (156, mathutils.Vector((-0.10, -0.02, 1.06)), look_quat(mathutils.Vector((-0.10, -0.02, 1.06)), screen_center)),
        (180, cam_enter_loc, rot_enter),
        (184, cam_enter_loc, rot_enter),
    ]
    for f, pos, quat in waypoints:
        bpy.context.scene.frame_set(f)
        cam_obj.location = pos
        cam_obj.rotation_quaternion = quat
        cam_obj.keyframe_insert(data_path="location", frame=f)
        cam_obj.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # Save inspectable editable .blend on D drive
    os.makedirs(blend_dir, exist_ok=True)
    blend_path = os.path.join(blend_dir, "hero_narrative_v3.blend")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(blend_path))

    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 95
    scene.eevee.taa_render_samples = 8
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False

    os.makedirs(render_dir, exist_ok=True)

    if quick_check:
        for f in (1, 72, 130, 180):
            scene.frame_set(f)
            scene.render.filepath = os.path.join(render_dir, f"check_{f:04d}.png")
            bpy.ops.render.render(write_still=True)
        print(f"Quick verification renders written to {render_dir}")
        return

    # Full render of frames 1..184 (Host Python `--assemble` blends 177..184 into crisp UI frames 185..300)
    scene.frame_start = 1
    scene.frame_end = 184
    scene.render.filepath = os.path.join(render_dir, "frame_####")
    bpy.ops.render.render(animation=True)
    print(f"Rendered Blender EEVEE frames 1..184 in {render_dir}")


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--screen-dir", default=r"D:\sentinel_ai_blender_assets\story_screen_frames")
    parser.add_argument("--blend-dir", default=r"D:\sentinel_ai_blender_assets\blend")
    parser.add_argument("--render-dir", default=r"D:\sentinel_ai_blender_assets\story_eevee_frames")
    parser.add_argument("--video-out", default=os.path.abspath(os.path.join(SCRIPT_DIR, "..", "public", "media", "sentinel-story-v3.mp4")))
    parser.add_argument("--poster-out", default=os.path.abspath(os.path.join(SCRIPT_DIR, "..", "public", "media", "sentinel-story-poster.png")))
    parser.add_argument("--quick-check", action="store_true")
    args = parser.parse_args(argv)

    if bpy is None:
        sys.stderr.write("Run via Blender CLI: blender --background --python build_hero_narrative_video.py\n")
        return 1

    build_and_render(
        args.screen_dir,
        args.blend_dir,
        args.render_dir,
        args.video_out,
        args.poster_out,
        quick_check=args.quick_check,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
