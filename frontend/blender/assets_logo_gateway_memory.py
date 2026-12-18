"""
SENTINEL AI — Blender Generators for:
  1. `sentinel_logo_shield.glb`: Brushed titanium angular S monolith + Indigo (#818CF8) neural core + armored shield perimeter
  2. `secure_gateway.glb`: Architectural Mechanical Chevron Blast Bulkhead Portal (`SecureGatewayAction` frames 1..60)
     — Replaces the circular fan disc with interlocking sliding titanium bulkhead doors + recessed Indigo biometric slit!
  3. `hindsight_memory.glb`: Obsidian matte silicon platform + Titanium & Indigo memory crystal towers & waveguides.
"""

from __future__ import annotations

import math
import os

import bmesh  # type: ignore[import-not-found]
import mathutils  # type: ignore[import-not-found]
from common_materials import (
    add_bevel,
    add_studio_lighting,
    assign_material,
    create_palette_materials,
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


def _add_curved_conduit(mats: dict, name: str, p0: tuple, p1: tuple, apex_z: float, mat_key: str, radius: float = 0.015) -> None:
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(2)
    mid = ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, apex_z)
    for idx, pt in enumerate((p0, mid, p1)):
        bp = spline.bezier_points[idx]
        bp.co = pt
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    assign_material(obj, mats[mat_key])


def build_sentinel_logo_shield(blend_dir: str, export_dir: str, preview_dir: str | None = None) -> None:
    """Machined brushed-titanium extruded S monolith + Indigo (#818CF8) neural core + aligned armored shield."""
    reset_scene(fps=30, frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0), rim_color=(0.506, 0.549, 0.973))

    pts = [
        (0.54, 0.0, 0.68),
        (-0.34, 0.0, 0.68),
        (-0.58, 0.0, 0.44),
        (-0.38, 0.0, 0.12),
        (0.38, 0.0, -0.10),
        (0.58, 0.0, -0.42),
        (0.34, 0.0, -0.68),
        (-0.54, 0.0, -0.68),
    ]

    curve = bpy.data.curves.new("SentinelMonolithS", type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.088
    curve.bevel_resolution = 6
    curve.resolution_u = 24
    spline = curve.splines.new("NURBS")
    spline.points.add(len(pts) - 1)
    for idx, (x, y, z) in enumerate(pts):
        spline.points[idx].co = (x, y, z, 1.0)
    spline.use_endpoint_u = True
    s_obj = bpy.data.objects.new("SentinelMonolithS", curve)
    bpy.context.collection.objects.link(s_obj)
    assign_material(s_obj, mats["titanium"])

    ic = bpy.data.curves.new("SentinelCoreFilament", type="CURVE")
    ic.dimensions = "3D"
    ic.bevel_depth = 0.028
    ic.bevel_resolution = 4
    ic.resolution_u = 24
    sp2 = ic.splines.new("NURBS")
    sp2.points.add(len(pts) - 1)
    for idx, (x, y, z) in enumerate(pts):
        sp2.points[idx].co = (x, y - 0.072, z, 1.0)
    sp2.use_endpoint_u = True
    core_obj = bpy.data.objects.new("SentinelCoreFilament", ic)
    bpy.context.collection.objects.link(core_obj)
    assign_material(core_obj, mats["teal"])

    shield_pts = [
        (0.0, 0.0, 1.44),
        (1.12, 0.0, 0.98),
        (1.14, 0.0, -0.06),
        (0.84, 0.0, -0.80),
        (0.0, 0.0, -1.44),
        (-0.84, 0.0, -0.80),
        (-1.14, 0.0, -0.06),
        (-1.12, 0.0, 0.98),
    ]
    x_axis = mathutils.Vector((1.0, 0.0, 0.0))
    for i in range(len(shield_pts)):
        p0 = shield_pts[i]
        p1 = shield_pts[(i + 1) % len(shield_pts)]
        mx = (p0[0] + p1[0]) * 0.5
        mz = (p0[2] + p1[2]) * 0.5
        vec = mathutils.Vector((p1[0] - p0[0], 0.0, p1[2] - p0[2]))
        seg_len = vec.length * 0.91
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
        armour = bpy.context.active_object
        armour.name = f"ShieldArmourPlate_{i:02d}"
        armour.scale = (seg_len, 0.095, 0.068)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        armour.rotation_euler = x_axis.rotation_difference(vec.normalized()).to_euler()
        armour.location = (mx, 0.0, mz)
        add_bevel(armour, 0.008, 3)
        assign_material(armour, mats["titanium"] if i % 2 == 0 else mats["anodized_laptop"])

    for idx, (vx, vy, vz) in enumerate(shield_pts):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=6,
            radius=0.056,
            depth=0.11,
            location=(vx, vy, vz),
            rotation=(math.pi / 2.0, 0, 0),
        )
        rivet = bpy.context.active_object
        rivet.name = f"ShieldVertexNode_{idx:02d}"
        add_bevel(rivet, 0.006, 2)
        assign_material(rivet, mats["teal"] if idx % 2 == 0 else mats["cyan_led"])

    if preview_dir:
        render_preview_png(
            os.path.join(preview_dir, "preview_logo_shield.png"),
            cam_loc=(0.45, -5.8, 0.25),
            look_at=(0.0, 0.0, 0.0),
            frame=1,
            lens_mm=42.0,
        )

    save_blend_and_glb("sentinel_logo_shield", blend_dir, export_dir)


def _create_chevron_door(name: str, is_left: bool, mat) -> object:
    """Create a heavy architectural interlocking chevron blast door leaf via bmesh."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    sign = -1.0 if is_left else 1.0
    # Outer edge at x = sign * 1.18, inner chevron seam interlocking neatly around x = 0!
    inner_pts = [
        (sign * 1.18, -0.09, -1.32),
        (sign * 0.00, -0.09, -1.32),
        (sign * 0.24 if is_left else -sign * 0.02, -0.09, -0.35),
        (-sign * 0.16 if is_left else sign * 0.20, -0.09, 0.00),
        (sign * 0.24 if is_left else -sign * 0.02, -0.09, 0.35),
        (sign * 0.00, -0.09, 1.32),
        (sign * 1.18, -0.09, 1.32),
    ]
    if not is_left:
        # Mirror cleanly so right door dovetails directly into left door's chevron notch
        inner_pts = [
            (1.18, -0.09, -1.32),
            (0.02, -0.09, -1.32),
            (0.26, -0.09, -0.35),
            (-0.14, -0.09, 0.00),
            (0.26, -0.09, 0.35),
            (0.02, -0.09, 1.32),
            (1.18, -0.09, 1.32),
        ]
    else:
        inner_pts = [
            (-1.18, -0.09, -1.32),
            (-1.18, -0.09, 1.32),
            (-0.02, -0.09, 1.32),
            (0.22, -0.09, 0.35),
            (-0.18, -0.09, 0.00),
            (0.22, -0.09, -0.35),
            (-0.02, -0.09, -1.32),
        ]

    front = [bm.verts.new(p) for p in inner_pts]
    back = [bm.verts.new((p[0], 0.09, p[2])) for p in inner_pts]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(inner_pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    assign_material(obj, mat)
    add_bevel(obj, 0.014, 2)
    return obj


def build_secure_gateway(blend_dir: str, export_dir: str, preview_dir: str | None = None) -> None:
    """
    Architectural Mechanical Vault Bulkhead Portal (`SecureGatewayAction` frames 1..60):
    Replaces any fan-like disc with sleek twin interlocking sliding titanium doors + recessed chamber depth.
    """
    reset_scene(fps=30, frame_end=60)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0), rim_color=(0.506, 0.549, 0.973))

    # Heavy Architectural Outer Portal Pillars, Top Header & Steel Threshold
    for sx in (-1.34, 1.34):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, -0.04, 0.0))
        pillar = bpy.context.active_object
        pillar.name = f"PortalBulkheadPillar_{'L' if sx < 0 else 'R'}"
        pillar.scale = (0.36, 0.56, 3.05)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        add_bevel(pillar, 0.025, 3)
        assign_material(pillar, mats["obsidian"])

        # Vertical Intel Blue / Mint optical channel recessed inside jamb
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx * 0.84, -0.28, 0.0))
        slit = bpy.context.active_object
        slit.name = f"PortalJambBeacon_{'L' if sx < 0 else 'R'}"
        slit.scale = (0.024, 0.02, 2.35)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        assign_material(slit, mats["teal"])

    for sz in (-1.45, 1.45):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.04, sz))
        lintel = bpy.context.active_object
        lintel.name = f"PortalHeaderBeam_{'Bot' if sz < 0 else 'Top'}"
        lintel.scale = (3.08, 0.62, 0.28)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        add_bevel(lintel, 0.02, 3)
        assign_material(lintel, mats["gunmetal"])

    # Interior Corridor Chamber illuminated behind doors when opened
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.85, 0.0))
    corridor = bpy.context.active_object
    corridor.name = "VaultInteriorChamber"
    corridor.scale = (2.25, 1.6, 2.55)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_material(corridor, mats["obsidian"])

    for rz in (-0.8, 0.0, 0.8):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 1.35, rz))
        arch_rib = bpy.context.active_object
        arch_rib.name = f"CorridorRib_{int(rz * 10)}"
        arch_rib.scale = (1.65, 0.04, 0.04)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        assign_material(arch_rib, mats["cyan_led"])

    # Twin Interlocking Chevron Sliding Titanium Vault Doors (`GatewayDoorLeft`, `GatewayDoorRight`)
    left_door = _create_chevron_door("GatewayDoorLeft", True, mats["gunmetal"])
    right_door = _create_chevron_door("GatewayDoorRight", False, mats["anodized_laptop"])

    # Brushed Titanium structural locking cleats bolted on each door leaf
    for door_obj, sign in ((left_door, -1.0), (right_door, 1.0)):
        for z_off in (-0.72, 0.0, 0.72):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sign * 0.56, -0.11, z_off))
            cleat = bpy.context.active_object
            cleat.name = f"{door_obj.name}_Cleat_{int(z_off * 10)}"
            cleat.scale = (0.48, 0.045, 0.14)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            add_bevel(cleat, 0.008, 2)
            assign_material(cleat, mats["titanium"])
            cleat.parent = door_obj

    # Central vertical optical lock seam (`GatewayOpticalSeam`)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.105, 0.0))
    seam = bpy.context.active_object
    seam.name = "GatewayOpticalSeam"
    seam.scale = (0.025, 0.03, 2.45)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_material(seam, mats["teal"])

    # Keyframe door parting (`SecureGatewayAction`: frame 1 locked, 28 verifying aperture, 60 wide open!)
    for f, offset, seam_alpha in ((1, 0.0, 1.0), (28, 0.14, 1.3), (60, 1.18, 0.05)):
        bpy.context.scene.frame_set(f)
        left_door.location = (-offset, 0.0, 0.0)
        left_door.keyframe_insert(data_path="location", frame=f)
        right_door.location = (offset, 0.0, 0.0)
        right_door.keyframe_insert(data_path="location", frame=f)
        seam.scale = (seam_alpha, 1.0, 1.0 if f < 60 else 0.02)
        seam.keyframe_insert(data_path="scale", frame=f)

    if preview_dir:
        render_preview_png(
            os.path.join(preview_dir, "preview_secure_gateway_locked.png"),
            cam_loc=(0.35, -4.6, 0.25),
            look_at=(0.0, 0.0, 0.0),
            frame=1,
            lens_mm=40.0,
        )
        render_preview_png(
            os.path.join(preview_dir, "preview_secure_gateway_open.png"),
            cam_loc=(0.25, -4.3, 0.25),
            look_at=(0.0, 0.3, 0.0),
            frame=60,
            lens_mm=40.0,
        )

    save_blend_and_glb("secure_gateway", blend_dir, export_dir)


def build_hindsight_memory(blend_dir: str, export_dir: str, preview_dir: str | None = None) -> None:
    """Obsidian silicon substrate + central Incident Vault Core + 3 Caged Indigo Memory Pylons + Waveguides."""
    reset_scene(fps=30, frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0.42), rim_color=(0.506, 0.549, 0.973))

    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=2.15, depth=0.08, location=(0, 0, -0.04))
    plinth = bpy.context.active_object
    plinth.name = "HindsightMemoryDeck"
    add_bevel(plinth, 0.015, 2)
    assign_material(plinth, mats["obsidian"])

    pcb_gltf = os.path.join(VENDOR_DIR, "circuit_board", "circuit_board_1k.gltf")
    if os.path.exists(pcb_gltf):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=pcb_gltf)
        for obj in set(bpy.data.objects) - before:
            obj.scale = (2.1, 2.1, 2.1)
            obj.location = (0, 0, 0.01)

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.38, depth=0.14, location=(0, 0, 0.07))
    core_base = bpy.context.active_object
    core_base.name = "IncidentCorePlinth"
    add_bevel(core_base, 0.012, 2)
    assign_material(core_base, mats["titanium"])

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.28, depth=0.72, location=(0, 0, 0.48))
    inc = bpy.context.active_object
    inc.name = "IncidentNodeVault"
    add_bevel(inc, 0.015, 3)
    assign_material(inc, mats["gunmetal"])

    for j in range(4):
        a = (j / 4.0) * math.pi * 2.0 + math.pi * 0.25
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
        rib = bpy.context.active_object
        rib.name = f"IncidentVaultRib_{j}"
        rib.scale = (0.045, 0.08, 0.74)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        rib.rotation_euler = (0, 0, a)
        rib.location = (math.cos(a) * 0.29, math.sin(a) * 0.29, 0.48)
        add_bevel(rib, 0.006, 2)
        assign_material(rib, mats["titanium"])

    bpy.ops.mesh.primitive_torus_add(major_radius=0.38, minor_radius=0.016, location=(0, 0, 0.64))
    collar = bpy.context.active_object
    collar.name = "IncidentNodeCollar"
    _smooth_object(collar)
    assign_material(collar, mats["cyan_led"])

    coords = [(-1.32, 0.74, 0.0), (1.32, 0.74, 0.0), (0.0, -1.36, 0.0)]
    for idx, (mx, my, mz) in enumerate(coords):
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.24, depth=0.14, location=(mx, my, mz + 0.07))
        m_base = bpy.context.active_object
        m_base.name = f"MemoryVaultPlinth_{idx:02d}"
        add_bevel(m_base, 0.01, 2)
        assign_material(m_base, mats["gunmetal"])

        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.068, depth=0.66, location=(mx, my, mz + 0.46))
        vault = bpy.context.active_object
        vault.name = f"MemoryCrystalVault_{idx:02d}"
        _smooth_object(vault)
        assign_material(vault, mats["teal"])

        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.22, depth=0.06, location=(mx, my, mz + 0.82))
        cap = bpy.context.active_object
        cap.name = f"MemoryVaultCap_{idx:02d}"
        add_bevel(cap, 0.008, 2)
        assign_material(cap, mats["titanium"])

        for k in range(4):
            a = (k / 4.0) * math.pi * 2.0 + math.pi * 0.25
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
            strut = bpy.context.active_object
            strut.name = f"MemoryCageStrut_{idx:02d}_{k}"
            strut.scale = (0.030, 0.030, 0.72)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            strut.rotation_euler = (0, 0, a)
            strut.location = (mx + math.cos(a) * 0.16, my + math.sin(a) * 0.16, mz + 0.46)
            assign_material(strut, mats["titanium"])

        _add_curved_conduit(
            mats,
            f"MemoryWaveguide_{idx:02d}",
            (0.0, 0.0, 0.64),
            (mx, my, 0.56),
            0.88,
            "teal",
            radius=0.016,
        )

    if preview_dir:
        render_preview_png(
            os.path.join(preview_dir, "preview_hindsight_memory.png"),
            cam_loc=(2.35, 2.45, 1.75),
            look_at=(0.0, 0.0, 0.40),
            frame=1,
            lens_mm=38.0,
        )

    save_blend_and_glb("hindsight_memory", blend_dir, export_dir)
