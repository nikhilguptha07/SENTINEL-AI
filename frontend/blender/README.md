# SENTINEL AI — Blender Asset Pipeline (`bpy`)

## Current Execution Status

**BLOCKED FOR BINARY GENERATION IN THIS WORKSPACE:**  
No local installation of **Blender** (`blender.exe` / Blender MCP integration) was detected on Windows during workspace inspection. Therefore, editable `.blend` source files and binary `.glb`/`.gltf` exports have **not** been generated or claimed here.

Once Blender 4.0+ is installed locally, run the deterministic seeded script suite below to compile all 11 editable `.blend` source files and optimized `.glb` exports directly into [frontend/public/models/](file:///d:/sentinal%20ai/frontend/public/models/):

```bash
cd frontend/blender
blender --background --python build_all_assets.py -- --blend-dir ./out_blend --export-dir ../public/models
```

## Included Scripts (`seed = 20260401`)

1. [common_materials.py](file:///d:/sentinal%20ai/frontend/blender/common_materials.py): Shared PBR Principled BSDF materials (`#08090B`, `#171A20`, `#FF173D`, `#14B8A6`, brushed titanium), 3-point studio lighting, and `.blend` + `.glb` exporter.
2. [assets_hero_story.py](file:///d:/sentinal%20ai/frontend/blender/assets_hero_story.py): `hero_workstation` (seated character + reaching right-arm click keyframes + hinged laptop + desk lamp) and `digital_investigation` (5-pod telemetry topology + animated scanner ring).
3. [assets_logo_gateway_memory.py](file:///d:/sentinal%20ai/frontend/blender/assets_logo_gateway_memory.py): `sentinel_logo_shield` (beveled metallic `S` + seeded particle-to-shield assembly), `secure_gateway` (3 rotating security rings), and `hindsight_memory` (memory crystal constellation).
4. [assets_simulations.py](file:///d:/sentinal%20ai/frontend/blender/assets_simulations.py): Six distinct simulation scenes (`sim_phishing`, `sim_brute_force`, `sim_malware`, `sim_account_compromise`, `sim_data_breach`, `sim_ddos`) with keyframed admin-approved containment domes.
5. [build_all_assets.py](file:///d:/sentinal%20ai/frontend/blender/build_all_assets.py): CLI orchestrator.

## React Three Fiber Integration

The frontend includes [gltfLoader.ts](file:///d:/sentinal%20ai/frontend/src/utils/gltfLoader.ts) and [manifest.json](file:///d:/sentinal%20ai/frontend/public/models/manifest.json) ready to load any exported `.glb` models, falling back seamlessly to multi-part procedural Three.js / R3F scenes while `.glb` assets remain ungenerated.
