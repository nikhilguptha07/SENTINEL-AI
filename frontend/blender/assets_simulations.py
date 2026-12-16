"""
SENTINEL AI — Six Distinct High-Detail Blender Simulation Environments:
  1. sim_phishing.glb           (Desk terminal + curved ultrawide screen + CC0 CCTV sentinel + layered lure frame)
  2. sim_brute_force.glb        (Vault lock drum + armored blast bezel + 8 radial brass/titanium tumbler pins)
  3. sim_malware.glb            (4-pod miniature hinged laptop cluster + fiber conduits + quarantine frame)
  4. sim_account_compromise.glb (Biometric hardware enclave + sculpted identity silhouette + dual gimbal + rogue card)
  5. sim_data_breach.glb        (10-bay 42U server rack + optical exfil pipeline + containment shutter gate)
  6. sim_ddos.glb               (Octagonal edge scrubbing spire + 4 phased antennas + baffled containment rings)
"""

from __future__ import annotations

import math
import os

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


def _add_mini_laptop(mats: dict, name: str, loc: tuple, compromised: bool = False) -> None:
    """Multi-part articulated mini CNC laptop (base, recessed pad, hinged screen bezel + panel) for LAN cluster."""
    lx, ly, lz = loc
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, ly, lz + 0.015))
    base = bpy.context.active_object
    base.name = f"{name}_Base"
    base.scale = (0.36, 0.25, 0.022)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(base, 0.005, 2)
    assign_material(base, mats["anodized_laptop"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, ly - 0.02, lz + 0.028))
    kb = bpy.context.active_object
    kb.name = f"{name}_KeyboardDeck"
    kb.scale = (0.30, 0.13, 0.005)
    bpy.ops.object.transform_apply(scale=True)
    assign_material(kb, mats["obsidian"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, ly - 0.145, lz + 0.135))
    lid = bpy.context.active_object
    lid.name = f"{name}_Lid"
    lid.scale = (0.36, 0.014, 0.23)
    lid.rotation_euler = (math.radians(-16), 0, 0)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(lid, 0.004, 2)
    assign_material(lid, mats["gunmetal"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lx, ly - 0.136, lz + 0.135))
    panel = bpy.context.active_object
    panel.name = f"{name}_Screen"
    panel.scale = (0.33, 0.006, 0.20)
    panel.rotation_euler = (math.radians(-16), 0, 0)
    bpy.ops.object.transform_apply(scale=True)
    assign_material(panel, mats["crimson"] if compromised else mats["cyan_led"])


def build_all_simulation_assets(blend_dir: str, export_dir: str, preview_dir: str | None = None) -> None:
    # 1. PHISHING — Workstation Terminal + Ultrawide Monitor + Desk Keyboard + CC0 CCTV + Framed OAuth Lure Card
    reset_scene(frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0.52), rim_color=(0.506, 0.549, 0.973))

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.05, 0.0))
    desk = bpy.context.active_object
    desk.name = "PhishingDeskSurface"
    desk.scale = (2.3, 1.35, 0.06)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(desk, 0.012, 3)
    assign_material(desk, mats["desk_walnut"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.18, 0.032))
    mat = bpy.context.active_object
    mat.name = "PhishingDeskMat"
    mat.scale = (1.15, 0.52, 0.006)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(mat, 0.002, 2)
    assign_material(mat, mats["desk_pad"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.08, 0.20, 0.048))
    kb = bpy.context.active_object
    kb.name = "PhishingDeskKeyboard"
    kb.scale = (0.48, 0.16, 0.018)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(kb, 0.004, 2)
    assign_material(kb, mats["gunmetal"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.26, 0.54))
    mon_chassis = bpy.context.active_object
    mon_chassis.name = "WorkstationMonitorChassis"
    mon_chassis.scale = (1.38, 0.048, 0.72)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(mon_chassis, 0.01, 3)
    assign_material(mon_chassis, mats["gunmetal"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.233, 0.54))
    mon_screen = bpy.context.active_object
    mon_screen.name = "PhishingDisplayPanel"
    mon_screen.scale = (1.30, 0.008, 0.65)
    bpy.ops.object.transform_apply(scale=True)
    assign_material(mon_screen, mats["obsidian"])

    # Slim cyan HUD header stripe inside main monitor rather than huge slab
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.227, 0.80))
    hud_bar = bpy.context.active_object
    hud_bar.name = "MonitorTelemetryBar"
    hud_bar.scale = (1.24, 0.006, 0.042)
    bpy.ops.object.transform_apply(scale=True)
    assign_material(hud_bar, mats["cyan_led"])

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.29, 0.16))
    stand = bpy.context.active_object
    stand.name = "MonitorAluminumStand"
    stand.scale = (0.14, 0.08, 0.30)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(stand, 0.008, 2)
    assign_material(stand, mats["titanium"])

    # Layered metallic + crimson OAuth Lure Intercept Card (chassis + crimson header strip)
    lure_pivot = bpy.data.objects.new("OAuthLureCardPivot", None)
    lure_pivot.location = (0.42, 0.12, 0.52)
    lure_pivot.rotation_euler = (0.06, 0, math.radians(-16))
    bpy.context.collection.objects.link(lure_pivot)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    lure_frame = bpy.context.active_object
    lure_frame.name = "SpoofedOAuthLureFrame"
    lure_frame.scale = (0.56, 0.022, 0.36)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(lure_frame, 0.008, 2)
    assign_material(lure_frame, mats["gunmetal"])
    lure_frame.parent = lure_pivot

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.013, 0.12))
    lure_bar = bpy.context.active_object
    lure_bar.name = "SpoofedOAuthAlertStripe"
    lure_bar.scale = (0.52, 0.006, 0.055)
    bpy.ops.object.transform_apply(scale=True)
    assign_material(lure_bar, mats["crimson"])
    lure_bar.parent = lure_pivot

    cam_gltf = os.path.join(VENDOR_DIR, "security_camera_01", "security_camera_01_1k.gltf")
    if os.path.exists(cam_gltf):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=cam_gltf)
        for obj in set(bpy.data.objects) - before:
            obj.location = (-0.82, -0.45, 0.88)
            obj.rotation_euler = (0, 0, math.radians(-35))

    if preview_dir:
        render_preview_png(os.path.join(preview_dir, "preview_sim_phishing.png"), (1.35, 2.05, 1.22), (0, -0.05, 0.48))
    save_blend_and_glb("sim_phishing", blend_dir, export_dir)

    # 2. BRUTE FORCE — Vault Lock Drum + Outer Armored Blast Frame + 8 Radial Brass/Crimson Tumbler Pistons
    reset_scene(frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0.48), rim_color=(0.506, 0.549, 0.973))

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.10, 0.48))
    plate = bpy.context.active_object
    plate.name = "VaultArmoredBlastPlate"
    plate.scale = (2.1, 0.24, 1.45)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(plate, 0.025, 3)
    assign_material(plate, mats["obsidian"])

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.92, depth=0.34, location=(0, -0.05, 0.48), rotation=(math.pi / 2.0, 0, 0))
    vault_drum = bpy.context.active_object
    vault_drum.name = "VaultLockHousing"
    add_bevel(vault_drum, 0.025, 3)
    _smooth_object(vault_drum)
    assign_material(vault_drum, mats["gunmetal"])

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.46, depth=0.42, location=(0, -0.08, 0.48), rotation=(math.pi / 2.0, 0, 0))
    core_plug = bpy.context.active_object
    core_plug.name = "VaultCorePlug"
    add_bevel(core_plug, 0.015, 2)
    _smooth_object(core_plug)
    assign_material(core_plug, mats["titanium"])

    for i in range(8):
        a = (i / 8.0) * math.pi * 2.0
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
        pin = bpy.context.active_object
        pin.name = f"TumblerLockPin_{i:02d}"
        pin.scale = (0.32, 0.08, 0.082)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        pin.rotation_euler = (0, -a, 0)
        pin.location = (math.cos(a) * 0.72, -0.24, 0.48 + math.sin(a) * 0.72)
        add_bevel(pin, 0.008, 2)
        assign_material(pin, mats["crimson"] if i % 2 == 0 else mats["titanium"])

    bpy.ops.mesh.primitive_torus_add(major_radius=1.04, minor_radius=0.030, location=(0, -0.26, 0.48), rotation=(math.pi / 2.0, 0, 0))
    ring = bpy.context.active_object
    ring.name = "BruteForceSensorRing"
    _smooth_object(ring)
    assign_material(ring, mats["crimson"])

    if preview_dir:
        render_preview_png(os.path.join(preview_dir, "preview_sim_brute_force.png"), (1.25, -3.5, 1.05), (0, -0.05, 0.48))
    save_blend_and_glb("sim_brute_force", blend_dir, export_dir)

    # 3. MALWARE — Multi-Desk Enterprise Pod Cluster + Fiber Floor Raceways + Patient-Zero Quarantine Cage
    reset_scene(frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0.32), rim_color=(0.506, 0.549, 0.973))

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=2.35, depth=0.08, location=(0, 0, -0.04))
    floor = bpy.context.active_object
    floor.name = "WorkstationPodDeck"
    add_bevel(floor, 0.015, 2)
    assign_material(floor, mats["obsidian"])

    pod_coords = [(-1.15, 0.68), (1.15, 0.68), (-1.15, -0.78), (1.15, -0.78), (0.0, 0.0)]
    for idx, (px, py) in enumerate(pod_coords):
        is_patient_zero = idx == 4
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, py, 0.16))
        desk_pod = bpy.context.active_object
        desk_pod.name = f"LanWorkstationDesk_{idx:02d}"
        desk_pod.scale = (0.58, 0.40, 0.035)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(desk_pod, 0.008, 2)
        assign_material(desk_pod, mats["gunmetal"])

        _add_mini_laptop(mats, f"LanNode_{idx:02d}", (px, py + 0.02, 0.18), compromised=is_patient_zero)

        if not is_patient_zero:
            # Optical cable trunk connecting center to edge desk
            mx, my = px * 0.5, py * 0.5
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
            cable = bpy.context.active_object
            cable.name = f"LanFiberTrunk_{idx:02d}"
            cable.scale = (math.hypot(px, py), 0.035, 0.018)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            cable.rotation_euler = (0, 0, math.atan2(py, px))
            cable.location = (mx, my, 0.02)
            assign_material(cable, mats["titanium"])

    bpy.ops.mesh.primitive_torus_add(major_radius=0.44, minor_radius=0.022, location=(0, 0, 0.28))
    q_ring = bpy.context.active_object
    q_ring.name = "QuarantineContainmentRing"
    _smooth_object(q_ring)
    assign_material(q_ring, mats["crimson"])

    if preview_dir:
        render_preview_png(os.path.join(preview_dir, "preview_sim_malware.png"), (2.25, 2.45, 1.65), (0, 0, 0.24))
    save_blend_and_glb("sim_malware", blend_dir, export_dir)

    # 4. ACCOUNT COMPROMISE — Biometric Enclave + Identity Hologram Bust + Twin Session Cards + Gimbal Rings
    reset_scene(frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0.48), rim_color=(0.506, 0.549, 0.973))

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=1.32, depth=0.14, location=(0, 0, 0.07))
    base = bpy.context.active_object
    base.name = "IdentityEnclavePedestal"
    add_bevel(base, 0.015, 2)
    assign_material(base, mats["obsidian"])

    pcb_gltf = os.path.join(VENDOR_DIR, "circuit_board", "circuit_board_1k.gltf")
    if os.path.exists(pcb_gltf):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=pcb_gltf)
        for obj in set(bpy.data.objects) - before:
            obj.scale = (1.6, 1.6, 1.6)
            obj.location = (0, 0, 0.14)

    for rx in (-0.82, 0.82):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, 0, 0.64))
        pylon = bpy.context.active_object
        pylon.name = f"BiometricScanArch_{'L' if rx < 0 else 'R'}"
        pylon.scale = (0.10, 0.16, 0.96)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(pylon, 0.012, 2)
        assign_material(pylon, mats["titanium"])

    # Geometric stylized Identity Emitter Core + Dual Concentric Gimbal Scanners
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.22, depth=0.42, location=(0, 0, 0.44))
    core = bpy.context.active_object
    core.name = "IdentityCoreEmitter"
    add_bevel(core, 0.015, 2)
    assign_material(core, mats["gunmetal"])

    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.14, location=(0, 0, 0.78))
    head_core = bpy.context.active_object
    head_core.name = "IdentityBiometricOrb"
    _smooth_object(head_core)
    assign_material(head_core, mats["teal"])

    bpy.ops.mesh.primitive_torus_add(major_radius=0.52, minor_radius=0.022, location=(0, 0, 0.68))
    id_ring = bpy.context.active_object
    id_ring.name = "LegitimateSessionRing"
    _smooth_object(id_ring)
    assign_material(id_ring, mats["teal"])

    bpy.ops.mesh.primitive_torus_add(major_radius=0.64, minor_radius=0.018, location=(0, 0, 0.68), rotation=(math.radians(32), 0, 0))
    rogue_ring = bpy.context.active_object
    rogue_ring.name = "RogueSessionMonitorRing"
    _smooth_object(rogue_ring)
    assign_material(rogue_ring, mats["crimson"])

    if preview_dir:
        render_preview_png(os.path.join(preview_dir, "preview_sim_account_compromise.png"), (2.05, -2.5, 1.35), (0, 0, 0.52))
    save_blend_and_glb("sim_account_compromise", blend_dir, export_dir)

    # 5. DATA BREACH — Enterprise 42U Glass Storage Rack + 10 Machined Drive Bays + Exfiltration Firewall Shutter
    reset_scene(frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0.70), rim_color=(0.506, 0.549, 0.973))

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.72))
    rack = bpy.context.active_object
    rack.name = "EnterpriseDatabaseRack42U"
    rack.scale = (0.84, 0.74, 1.44)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(rack, 0.018, 3)
    assign_material(rack, mats["obsidian"])

    for sx in (-0.43, 0.43):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, 0, 0.72))
        st = bpy.context.active_object
        st.name = f"ServerSideTrim_{'L' if sx < 0 else 'R'}"
        st.scale = (0.04, 0.78, 1.46)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(st, 0.008, 2)
        assign_material(st, mats["titanium"])

    for i in range(10):
        bz = 0.18 + i * 0.12
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.375, bz))
        bay = bpy.context.active_object
        bay.name = f"StorageDriveTray_{i:02d}"
        bay.scale = (0.72, 0.035, 0.075)
        bpy.ops.object.transform_apply(scale=True)
        add_bevel(bay, 0.004, 2)
        assign_material(bay, mats["gunmetal"])

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-0.28, 0.396, bz))
        led = bpy.context.active_object
        led.name = f"DriveBayStatusLED_{i:02d}"
        led.scale = (0.06, 0.01, 0.018)
        bpy.ops.object.transform_apply(scale=True)
        assign_material(led, mats["crimson"] if i in (2, 5, 7) else mats["cyan_led"])

    # External Optical Exfil Conduit & Crimson DLP Containment Baffle beside Rack
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.86, 0.0, 0.72))
    dlp_gate = bpy.context.active_object
    dlp_gate.name = "DLPContainmentShutter"
    dlp_gate.scale = (0.08, 0.56, 0.92)
    bpy.ops.object.transform_apply(scale=True)
    add_bevel(dlp_gate, 0.01, 2)
    assign_material(dlp_gate, mats["gunmetal"])

    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.032, depth=0.45, location=(0.64, 0, 0.66), rotation=(0, math.pi / 2.0, 0))
    pipe = bpy.context.active_object
    pipe.name = "ExfilEgressConduit"
    _smooth_object(pipe)
    assign_material(pipe, mats["crimson"])

    if preview_dir:
        render_preview_png(os.path.join(preview_dir, "preview_sim_data_breach.png"), (2.05, 2.75, 1.35), (0.15, 0, 0.68))
    save_blend_and_glb("sim_data_breach", blend_dir, export_dir)

    # 6. DDoS — Octagonal Edge Scrubbing Spire + 4 Phased Ingress Arrays + Heat-Sink Ribs + Baffle Rings
    reset_scene(frame_end=120)
    mats = create_palette_materials()
    add_studio_lighting(target=(0, 0, 0.58), rim_color=(0.506, 0.549, 0.973))

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.44, depth=1.35, location=(0, 0, 0.68))
    spire = bpy.context.active_object
    spire.name = "EdgeScrubbingSpire"
    add_bevel(spire, 0.02, 2)
    assign_material(spire, mats["gunmetal"])

    for i in range(4):
        a = (i / 4.0) * math.pi * 2.0 + math.pi * 0.25
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
        panel = bpy.context.active_object
        panel.name = f"PhasedIngressArray_{i:02d}"
        panel.scale = (0.42, 0.055, 0.72)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        panel.rotation_euler = (math.radians(-14), 0, a + math.pi * 0.5)
        panel.location = (math.cos(a) * 0.92, math.sin(a) * 0.92, 0.48)
        add_bevel(panel, 0.01, 2)
        assign_material(panel, mats["titanium"])

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.0))
        strut = bpy.context.active_object
        strut.name = f"ArrayMountStrut_{i:02d}"
        strut.scale = (0.48, 0.05, 0.05)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        strut.rotation_euler = (0, 0, a)
        strut.location = (math.cos(a) * 0.68, math.sin(a) * 0.68, 0.42)
        assign_material(strut, mats["obsidian"])

    for tz, mr in ((0.42, 1.05), (0.96, 0.88)):
        bpy.ops.mesh.primitive_torus_add(major_radius=mr, minor_radius=0.028, location=(0, 0, tz))
        collar = bpy.context.active_object
        collar.name = f"TrafficScrubberRing_{int(tz*10)}"
        _smooth_object(collar)
        assign_material(collar, mats["crimson"])

    if preview_dir:
        render_preview_png(os.path.join(preview_dir, "preview_sim_ddos.png"), (2.35, 2.45, 1.55), (0, 0, 0.58))
    save_blend_and_glb("sim_ddos", blend_dir, export_dir)
