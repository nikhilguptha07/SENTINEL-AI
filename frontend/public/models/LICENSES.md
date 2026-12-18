# SENTINEL AI — 3D Asset Provenance & License Inventory

All editable `.blend` source files and vendor source archives are stored safely outside Git on `D:\sentinel_ai_blender_assets\`, while optimized compiled `.glb` models live in `frontend/public/models/` for offline-capable Vite/Three.js serving.

| Asset / Model | Author / Source | License | Usage & Notes |
|---|---|---|---|
| `AIAN_M_1_Busi.glb` (`ValidOperator`) | Tiffany Do / `c-frame/valid-avatars-glb` (`avatars/AIAN/AIAN_M_1_Busi.glb`) | **MIT License** (Copyright 2022 Tiffany Do) | Photorealistic clothed adult business-attire human engineer (99-bone skeleton + 5-finger articulated hands + natural hair/anatomy), stripped of unused speech shape keys and re-animated in Blender (`HeroOperatorAction` in `hero_workstation.blend` / `.glb`). |
| `desk_lamp_arm_01` | Poly Haven (`polyhaven.com`) | **CC0 1.0 (Public Domain)** | Articulated studio desk lamp integrated into `hero_workstation`. |
| `circuit_board` | Poly Haven (`polyhaven.com`) | **CC0 1.0 (Public Domain)** | High-detail hardware circuit substrate integrated into `digital_investigation`, `hindsight_memory`, and `sim_account_compromise`. |
| `security_camera_01` | Poly Haven (`polyhaven.com`) | **CC0 1.0 (Public Domain)** | Physical security hardware mounted in `sim_phishing`. |
| `classic_laptop` | Poly Haven (`polyhaven.com`) | **CC0 1.0 (Public Domain)** | Reference asset archived in `D:\sentinel_ai_blender_assets\vendor\`. |
| Workstation, CNC Laptop, Desk, Chair, Telemetry Racks, Mechanical Titanium Iris Gateway (`secure_gateway`), Metallic S-Shield (`sentinel_logo_shield`), and 6 Sim Modules | SENTINEL AI (`frontend/blender/*.py`) | **Project MIT License** | Deterministically modeled & keyframed in Blender 4.2.9 LTS (`seed = 20260401`) with PBR Principled BSDF materials (`#050608`, `#08090B`, `#171A20`, `#1C1F26`, `#FF173D`, `#14B8A6`, brushed titanium). |
