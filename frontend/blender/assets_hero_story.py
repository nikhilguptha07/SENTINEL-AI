"""
SENTINEL AI — Realistic Workstation & Digital Investigation Blender Generators.
Combines MIT realistic rigged adult engineer (`ValidOperator_unpacked.glb` / `AIAN_M_1_Busi.glb`)
+ Poly Haven CC0 `desk_lamp_arm_01` / `circuit_board` with flush-hinged CNC laptop, ergonomic
chair, acoustic studio room, and cyber-forensic hardware racks.
"""

from __future__ import annotations

import math
import os

import bmesh  # type: ignore[import-not-found]
from common_materials import (
    add_bevel,
    add_studio_lighting,
    aim_bone_world,
    assign_material,
    create_palette_materials,
    keyframe_bones,
    render_preview_png,
    reset_scene,
    save_blend_and_glb,
)

try:
    import bpy  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    bpy = None

VENDOR_DIR = r"D:\sentinel_ai_blender_assets\vendor"


def _smooth_object(obj) -> None:
    if obj.type != "MESH":
        return
    for poly in obj.data.polygons:
        poly.use_smooth = True


def _build_ergonomic_chair(mats: dict, origin=(0.0, 0.14, 0.0)) -> None:
    ox, oy, oz = origin
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ox, oy, oz + 0.47))
    seat = bpy.context.active_object
    seat.name = "ChairSeatCushion"
    seat.scale = (0.48, 0.44, 0.075)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(seat, 0.025, 3)
    _smooth_object(seat)
    assign_material(seat, mats["obsidian"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ox, oy + 0.22, oz + 0.84))
    back = bpy.context.active_object
    back.name = "ChairBackrest"
    back.scale = (0.42, 0.055, 0.56)
    back.rotation_euler = (math.radians(-7), 0, 0)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(back, 0.02, 3)
    _smooth_object(back)
    assign_material(back, mats["obsidian"])

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.032, depth=0.38, location=(ox, oy, oz + 0.24))
    stem = bpy.context.active_object
    stem.name = "ChairPneumaticStem"
    _smooth_object(stem)
    assign_material(stem, mats["gunmetal"])

    for i in range(5):
        a = (i / 5.0) * math.pi * 2.0
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
        leg = bpy.context.active_object
        leg.name = f"ChairBaseLeg_{i}"
        leg.scale = (0.30, 0.04, 0.03)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        leg.rotation_euler = (0, 0, a)
        leg.location = (ox + math.cos(a) * 0.16, oy + math.sin(a) * 0.16, oz + 0.055)
        add_bevel(leg, 0.008, 2)
        assign_material(leg, mats["gunmetal"])

    for sx in (-0.25, 0.25):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(ox + sx, oy - 0.01, oz + 0.65))
        armrest = bpy.context.active_object
        armrest.name = f"ChairArmrest_{'L' if sx > 0 else 'R'}"
        armrest.scale = (0.052, 0.26, 0.028)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(armrest, 0.008, 2)
        assign_material(armrest, mats["gunmetal"])


def _build_bmesh_display_quad(name: str, width: float, height: float, y_offset: float, z_bottom: float, mat):
    """Create a vertical +Y-facing quad with exact [0..1] UVs in local X-Z coordinates."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    hw = width * 0.5
    v0 = bm.verts.new((-hw, y_offset, z_bottom))
    v1 = bm.verts.new((hw, y_offset, z_bottom))
    v2 = bm.verts.new((hw, y_offset, z_bottom + height))
    v3 = bm.verts.new((-hw, y_offset, z_bottom + height))
    # Winding order so normal points cleanly toward +Y (toward operator at y > 0)
    face = bm.faces.new((v1, v0, v3, v2))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    # Facing -Y toward the quad: +X (v1) is on the LEFT (u=0.0) and -X (v0) is on the RIGHT (u=1.0)
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    assign_material(obj, mat)
    return obj


def _build_workstation_laptop(mats: dict, origin=(0.0, -0.40, 0.744)) -> None:
    """Precision CNC aluminum laptop with parented hinge pivot & bmesh vertical UV screen."""
    lx, ly, lz = origin

    # Bottom unibody base
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, ly, lz + 0.008))
    base = bpy.context.active_object
    base.name = "LaptopChassisBase"
    base.scale = (0.42, 0.28, 0.014)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(base, 0.0035, 3)
    assign_material(base, mats["anodized_laptop"])

    # Glass trackpad in palmrest
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, ly + 0.075, lz + 0.0155))
    trackpad = bpy.context.active_object
    trackpad.name = "LaptopTrackpad"
    trackpad.scale = (0.14, 0.088, 0.002)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(trackpad, 0.001, 2)
    assign_material(trackpad, mats["trackpad_glass"])

    # 60 sculptural chiclet keycaps
    for row in range(5):
        ky = ly - 0.090 + row * 0.021
        for col in range(12):
            kx = lx - 0.154 + col * 0.028
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(kx, ky, lz + 0.0162))
            key = bpy.context.active_object
            key.name = f"LaptopKey_r{row}_c{col}"
            key.scale = (0.023, 0.017, 0.0035)
            bpy.ops.object.transform_apply(scale=True)
            assign_material(key, mats["keycap_matte"])

    # Hinge barrel flush with rear edge of base
    hinge_y = ly - 0.134
    hinge_z = lz + 0.014
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24,
        radius=0.007,
        depth=0.31,
        location=(lx, hinge_y, hinge_z),
        rotation=(0, math.pi / 2.0, 0),
    )
    hinge = bpy.context.active_object
    hinge.name = "LaptopHinge"
    _smooth_object(hinge)
    assign_material(hinge, mats["titanium"])

    # Empty parented at hinge axis so lid, bezel & bmesh screen rotate flush together
    pivot = bpy.data.objects.new("LaptopLidPivot", None)
    pivot.location = (lx, hinge_y, hinge_z)
    bpy.context.collection.objects.link(pivot)

    lid_h = 0.268
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, lid_h * 0.5))
    lid = bpy.context.active_object
    lid.name = "LaptopDisplayLid"
    lid.scale = (0.42, 0.007, lid_h)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(lid, 0.0025, 3)
    assign_material(lid, mats["anodized_laptop"])
    lid.parent = pivot

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.004, lid_h * 0.5))
    bezel = bpy.context.active_object
    bezel.name = "LaptopDisplayBezel"
    bezel.scale = (0.408, 0.002, 0.256)
    bpy.ops.object.transform_apply(scale=True)
    assign_material(bezel, mats["obsidian"])
    bezel.parent = pivot

    # Exact bmesh 16:9 display quad facing +Y toward operator (`0.392m x 0.2205m`)
    screen = _build_bmesh_display_quad(
        name="LaptopDisplayMesh",
        width=0.392,
        height=0.2205,
        y_offset=0.0056,
        z_bottom=0.022,
        mat=mats["cyan_led"],
    )
    screen.parent = pivot

    # Tilted open ~106 degrees backward (+16 deg around local +X leans top -Y away from operator cleanly!)
    pivot.rotation_euler = (math.radians(16), 0, 0)


def _strip_morph_targets_and_teeth() -> None:
    """Optimize GLB size (~21 MB -> ~3 MB) by dropping unused speech shape keys & internal teeth meshes."""
    for obj in list(bpy.data.objects):
        if obj.name in ("h_TeethUp", "h_TeethDown") or obj.name.startswith("Icosphere"):
            bpy.data.objects.remove(obj, do_unlink=True)
            continue
        if obj.type == "MESH" and obj.data.shape_keys:
            obj.shape_key_clear()


def _pose_seated_operator(arm_obj) -> None:
    """
    Pose MIT `AIAN_M_1_Busi` armature into seated ergonomic desk posture (`arm.location = (0, 0.16, -0.44)`),
    with arms & fingers above desk surface (`z > 0.76m`) and 150-frame action:
    Typing -> Noticing popup -> Trackpad reach & click (f72) -> Compromise recoil (f108) -> Alert watch.
    """
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    # Lower character dynamically by measuring rest Hips position (`Reference` bone origin sits ~ -2.63m in source GLB!)
    hips_pb = arm_obj.pose.bones.get("Hips")
    hips_rest = (arm_obj.matrix_world @ hips_pb.head.copy()) if hips_pb else (0.0, 0.24, -2.63)
    arm_obj.location = (
        0.0 - hips_rest[0],
        0.16 - hips_rest[1],
        0.565 - hips_rest[2],
    )
    bpy.context.view_layer.update()

    # Seated thighs & bent calves clearly in front of chair under desk
    aim_bone_world(arm_obj, "LeftUpLeg", (0.08, -0.96, 0.14))
    aim_bone_world(arm_obj, "LeftLeg", (0.02, -0.14, -0.99))
    aim_bone_world(arm_obj, "RightUpLeg", (-0.08, -0.96, 0.14))
    aim_bone_world(arm_obj, "RightLeg", (-0.02, -0.14, -0.99))

    # Gentle finger curl over keys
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
        aim_bone_world(arm_obj, "Head", (head_yaw, -0.24 + head_pitch_extra, 0.94))

        # Keep shoulders angled forward & slightly outward, elbows hovering cleanly above desk (`z~0.80m`)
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

    # Frame 1: Routine engineering triage typing over keyboard
    set_pose(
        frame=1,
        spine_lean_fwd=0.06,
        head_yaw=0.0,
        head_pitch_extra=-0.04,
        left_forearm_dir=(-0.38, -0.92, -0.02),
        right_arm_dir=(-0.28, -0.44, -0.85),
        right_forearm_dir=(0.38, -0.92, -0.02),
        right_hand_dir=(0.12, -0.94, -0.24),
        index_curl_deg=18.0,
    )
    # Frame 24: Typing left-right finger cadence
    set_pose(
        frame=24,
        spine_lean_fwd=0.08,
        head_yaw=-0.03,
        head_pitch_extra=-0.05,
        left_forearm_dir=(-0.36, -0.93, 0.03),
        right_arm_dir=(-0.26, -0.46, -0.84),
        right_forearm_dir=(0.34, -0.94, 0.02),
        right_hand_dir=(0.10, -0.95, -0.18),
        index_curl_deg=26.0,
    )
    # Frame 50: Spotting suspicious SSO alert -> move hand cleanly onto trackpad
    set_pose(
        frame=50,
        spine_lean_fwd=0.14,
        head_yaw=-0.10,
        head_pitch_extra=0.0,
        left_forearm_dir=(-0.38, -0.92, -0.02),
        right_arm_dir=(-0.20, -0.52, -0.83),
        right_forearm_dir=(0.24, -0.97, 0.03),
        right_hand_dir=(0.04, -0.96, -0.14),
        index_curl_deg=12.0,
    )
    # Frame 72: Click down on trackpad button!
    set_pose(
        frame=72,
        spine_lean_fwd=0.15,
        head_yaw=-0.11,
        head_pitch_extra=0.0,
        left_forearm_dir=(-0.38, -0.92, -0.02),
        right_arm_dir=(-0.18, -0.54, -0.82),
        right_forearm_dir=(0.20, -0.98, -0.04),
        right_hand_dir=(0.02, -0.94, -0.26),
        index_curl_deg=42.0,
    )
    # Frame 84: Finger release right as compromise flashes crimson
    set_pose(
        frame=84,
        spine_lean_fwd=0.13,
        head_yaw=-0.06,
        head_pitch_extra=0.04,
        left_forearm_dir=(-0.38, -0.92, -0.02),
        right_arm_dir=(-0.22, -0.50, -0.84),
        right_forearm_dir=(0.24, -0.96, 0.06),
        right_hand_dir=(0.06, -0.95, -0.10),
        index_curl_deg=15.0,
    )
    # Frame 112: Natural upright recoil away from display upon compromise alert
    set_pose(
        frame=112,
        spine_lean_fwd=-0.03,
        head_yaw=0.06,
        head_pitch_extra=0.08,
        left_forearm_dir=(-0.42, -0.88, 0.05),
        right_arm_dir=(-0.34, -0.34, -0.87),
        right_forearm_dir=(0.36, -0.91, 0.10),
        right_hand_dir=(0.14, -0.96, -0.08),
        index_curl_deg=18.0,
    )
    # Frame 150: Alert monitoring finish
    set_pose(
        frame=150,
        spine_lean_fwd=0.04,
        head_yaw=0.01,
        head_pitch_extra=0.02,
        left_forearm_dir=(-0.38, -0.92, -0.02),
        right_arm_dir=(-0.30, -0.40, -0.86),
        right_forearm_dir=(0.36, -0.92, 0.04),
        right_hand_dir=(0.12, -0.96, -0.16),
        index_curl_deg=20.0,
    )

    if arm_obj.animation_data and arm_obj.animation_data.action:
        arm_obj.animation_data.action.name = "HeroOperatorAction"

    bpy.ops.object.mode_set(mode="OBJECT")


def build_hero_workstation(blend_dir: str, export_dir: str, preview_dir: str | None = None) -> None:
    reset_scene(fps=30, frame_end=150)
    mats = create_palette_materials()
    add_studio_lighting(target=(0.0, -0.34, 0.88), rim_color=(0.506, 0.549, 0.973))

    # 1. Architectural Floor & Acoustic Studio Back Wall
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

    # 2. Desk, legs, mat, smooth mug, mouse
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.48, 0.725))
    desk_top = bpy.context.active_object
    desk_top.name = "WorkstationDeskTop"
    desk_top.scale = (1.68, 0.82, 0.035)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(desk_top, 0.008, 3)
    assign_material(desk_top, mats["desk_walnut"])

    for lx in (-0.76, 0.76):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, -0.48, 0.355))
        leg = bpy.context.active_object
        leg.name = f"DeskSteelFrame_{'L' if lx > 0 else 'R'}"
        leg.scale = (0.05, 0.72, 0.71)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(leg, 0.006, 2)
        assign_material(leg, mats["gunmetal"])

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

    # 3. CC0 Poly Haven Articulated Desk Lamp
    lamp_gltf = os.path.join(VENDOR_DIR, "desk_lamp_arm_01", "desk_lamp_arm_01_1k.gltf")
    if os.path.exists(lamp_gltf):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=lamp_gltf)
        for obj in set(bpy.data.objects) - before:
            obj.location.x += -0.62
            obj.location.y += -0.64
            obj.location.z += 0.742
            obj.rotation_euler.z += math.radians(-38)

    # 4. Ergonomic Chair + Flush-Hinged CNC Laptop
    _build_ergonomic_chair(mats, origin=(0.0, 0.14, 0.0))
    _build_workstation_laptop(mats, origin=(0.0, -0.40, 0.744))

    # 5. Realistic MIT Business-Attire Rigged Operator (`ValidOperator_unpacked.glb`)
    valid_glb = os.path.join(VENDOR_DIR, "ValidOperator_unpacked.glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=valid_glb)
    imported_objs = set(bpy.data.objects) - before
    arm_obj = None
    for obj in imported_objs:
        if obj.type == "ARMATURE":
            arm_obj = obj
    _strip_morph_targets_and_teeth()
    if arm_obj is not None:
        _pose_seated_operator(arm_obj)

    if preview_dir:
        render_preview_png(
            os.path.join(preview_dir, "preview_hero_over_shoulder.png"),
            cam_loc=(-0.72, 0.68, 1.42),
            look_at=(0.0, -0.32, 0.90),
            frame=72,
            lens_mm=36.0,
        )
        render_preview_png(
            os.path.join(preview_dir, "preview_hero_desk_quarter.png"),
            cam_loc=(0.95, 0.52, 1.30),
            look_at=(0.0, -0.18, 0.88),
            frame=1,
            lens_mm=36.0,
        )

    save_blend_and_glb("hero_workstation", blend_dir, export_dir)


def _add_machined_server_rack(mats: dict, name: str, pos: tuple, height: float) -> None:
    rx, ry, rz = pos
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, ry, rz + height * 0.5))
    body = bpy.context.active_object
    body.name = f"{name}_Chassis"
    body.scale = (0.42, 0.34, height)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(body, 0.012, 3)
    assign_material(body, mats["obsidian"])

    for sx in (-0.215, 0.215):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx + sx, ry, rz + height * 0.5))
        rail = bpy.context.active_object
        rail.name = f"{name}_Rail_{'L' if sx < 0 else 'R'}"
        rail.scale = (0.024, 0.36, height * 0.98)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(rail, 0.004, 2)
        assign_material(rail, mats["titanium"])

    bays = max(3, int(height / 0.16))
    for i in range(bays):
        bz = rz + 0.10 + i * ((height - 0.18) / max(1, bays - 1))
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, ry + 0.165, bz))
        blade = bpy.context.active_object
        blade.name = f"{name}_Bay_{i:02d}"
        blade.scale = (0.36, 0.028, 0.058)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(blade, 0.003, 2)
        assign_material(blade, mats["gunmetal"])

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx - 0.14, ry + 0.182, bz))
        led = bpy.context.active_object
        led.name = f"{name}_BayLED_{i:02d}"
        led.scale = (0.04, 0.008, 0.014)
        bpy.ops.object.transform_apply(scale=True)
        assign_material(led, mats["cyan_led"])


def _add_hindsight_vault_pylon(mats: dict, name: str, pos: tuple) -> None:
    """Machined hexagonal titanium cage housing a restrained inner teal Hindsight optical core."""
    px, py, pz = pos
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.22, depth=0.14, location=(px, py, pz + 0.07))
    plinth = bpy.context.active_object
    plinth.name = f"{name}_Base"
    add_bevel(plinth, 0.01, 2)
    assign_material(plinth, mats["gunmetal"])

    # Slim inner teal waveguide core (NOT a fat pastel block)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.052, depth=0.62, location=(px, py, pz + 0.46))
    core = bpy.context.active_object
    core.name = f"{name}_WaveguideCore"
    _smooth_object(core)
    assign_material(core, mats["teal"])

    # Outer titanium armor cap & slats
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.20, depth=0.06, location=(px, py, pz + 0.80))
    cap = bpy.context.active_object
    cap.name = f"{name}_Cap"
    add_bevel(cap, 0.008, 2)
    assign_material(cap, mats["titanium"])

    for i in range(4):
        a = (i / 4.0) * math.pi * 2.0 + math.pi * 0.25
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
        strut = bpy.context.active_object
        strut.name = f"{name}_CageStrut_{i}"
        strut.scale = (0.028, 0.028, 0.68)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        strut.rotation_euler = (0, 0, a)
        strut.location = (px + math.cos(a) * 0.15, py + math.sin(a) * 0.15, pz + 0.46)
        assign_material(strut, mats["gunmetal"])


def _add_conduit_arc(mats: dict, name: str, start: tuple, end: tuple, arc_height: float, mat_key: str) -> None:
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.014
    curve.bevel_resolution = 4
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(2)
    mid = ((start[0] + end[0]) * 0.5, (start[1] + end[1]) * 0.5, max(start[2], end[2]) + arc_height)
    for idx, pt in enumerate((start, mid, end)):
        bp = spline.bezier_points[idx]
        bp.co = pt
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    assign_material(obj, mats[mat_key])


def build_digital_investigation(blend_dir: str, export_dir: str, preview_dir: str | None = None) -> None:
    """Evidence-driven forensic hardware topology with silicon board substrate & machined telemetry bays."""
    reset_scene(fps=30, frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0.0, 0.0, 0.45), rim_color=(0.506, 0.549, 0.973))

    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=2.7, depth=0.06, location=(0, 0, -0.05))
    base = bpy.context.active_object
    base.name = "InvestigationDeckBase"
    add_bevel(base, 0.015, 2)
    assign_material(base, mats["obsidian"])

    pcb_gltf = os.path.join(VENDOR_DIR, "circuit_board", "circuit_board_1k.gltf")
    if os.path.exists(pcb_gltf):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=pcb_gltf)
        for obj in set(bpy.data.objects) - before:
            obj.scale = (2.4, 2.4, 2.4)
            obj.location = (0, 0, 0.008)

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.46, depth=0.16, location=(0, 0, 0.08))
    core_plinth = bpy.context.active_object
    core_plinth.name = "IncidentCorePlinth"
    add_bevel(core_plinth, 0.012, 3)
    assign_material(core_plinth, mats["gunmetal"])

    _add_machined_server_rack(mats, "IncidentCoreRack", (0.0, 0.0, 0.16), height=0.82)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.58, minor_radius=0.018, location=(0, 0, 0.56))
    alert_ring = bpy.context.active_object
    alert_ring.name = "IncidentAlertCollar"
    _smooth_object(alert_ring)
    assign_material(alert_ring, mats["crimson"])

    rack_coords = [(-1.55, 0.45, 0.0), (1.55, 0.45, 0.0), (-1.25, -1.25, 0.0), (1.25, -1.25, 0.0)]
    for idx, (rx, ry, rz) in enumerate(rack_coords):
        _add_machined_server_rack(mats, f"ServiceRack_{idx:02d}", (rx, ry, rz), height=0.72)
        _add_conduit_arc(mats, f"ServiceConduit_{idx:02d}", (0.0, 0.0, 0.45), (rx, ry, 0.38), 0.18, "gunmetal")

    mem_coords = [(-0.92, 1.38, 0.0), (0.92, 1.38, 0.0), (0.0, -1.55, 0.0)]
    for idx, (mx, my, mz) in enumerate(mem_coords):
        _add_hindsight_vault_pylon(mats, f"HindsightPylon_{idx:02d}", (mx, my, mz))
        _add_conduit_arc(mats, f"MemoryConduit_{idx:02d}", (0.0, 0.0, 0.56), (mx, my, 0.52), 0.28, "teal")

    if preview_dir:
        render_preview_png(
            os.path.join(preview_dir, "preview_digital_investigation.png"),
            cam_loc=(2.35, 2.55, 1.85),
            look_at=(0.0, 0.0, 0.46),
            frame=1,
            lens_mm=38.0,
        )

    save_blend_and_glb("digital_investigation", blend_dir, export_dir)
