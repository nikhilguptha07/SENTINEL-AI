# SENTINEL AI — Frontend Application

**Owner:** Member 1 — Nikhil (`@nikhilguptha07`, Repository Owner & Frontend Developer)
**Branch:** `feature/frontend`
**Brand Tagline:** *From Incident to Intelligence.*

---

## Architecture & Implemented Stack

- **Core:** React 18, TypeScript (strict mode), Vite, Tailwind CSS, shadcn/ui-style glassmorphism primitives
- **3D, Motion & Audio:** Three.js (`^0.170.0`), React Three Fiber (`8.18.0`), Drei (`9.122.0`), GLSL glitch shader, GSAP (`3.15.1`), Motion (`15.0.3`), Howler.js (`2.2.4` muted by default)
- **State, Routing & HTTP:** Zustand (theme, audio, motion preferences), React Router v7, TanStack Query, Axios (with response contract validation)
- **Data Viz & Icons:** Recharts, Lucide React
- **Auth & Contracts:** Supabase Auth (`@supabase/supabase-js` public Anon key only), REST API contracts per `docs/API_CONTRACT.md`, explicit Mock API Adapter (`allowMockFallback = false` in production builds)

---

## Routes

- `/` — Fullscreen 3D incident storytelling entrance (**Workstation Activity -> Compromise -> AI Investigation -> Hindsight Recall -> Evidence-Informed Recovery**) that docks after completion to a persistent top-right mini-player (`CinematicStoryPlayer`), revealing the landing page and independent seeded **SENTINEL AI** signature S-shield emblem underneath
- `/dashboard` — Bento Grid Command Center Overview
- `/incidents/new` — Incident Submission
- `/analysis` — Incident Analysis & Triage
- `/history` — Incident History (Table & Bento Cards)
- `/memory` — Hindsight Memory Intelligence & Failed Fix Registry
- `/compare` — Flagship **Hindsight Memory ON vs OFF** Comparison with 3D/2D `MemoryGraph`
- `/feedback` — Engineer Feedback & Hindsight Retention
- `/response` — Hybrid Response Center (Preauthorized vs Admin-Gated Approvals)
- `/monitoring`, `/ai-analyst`, `/assets`, `/reports` — Command Center Operational Modules
- `/simulations` — 6-Scenario 3D Cybersecurity Simulation Sandbox (isolated synthetic simulations with admin approval gate)
- `/auth` — **SENTINEL Secure Gateway** (3D rotating metallic rings & identity verification)
- `/settings` — Adapter Mode, `/health` Diagnostics, Audio & Motion Preferences
- `/design-system` — Dev-only Glassmorphism Showcase

---

## Local Setup & Validation

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

```bash
npm run lint
npm run typecheck
npm run test
npm run build
```

---

## Design Specs, Blender Pipeline & Security Advisories

- **Figma Design Specs ([design-specs/](file:///d:/sentinal%20ai/frontend/design-specs/DESIGN_SYSTEM_SPEC.md)):** Deterministic token, lighting, layout grid, and docking specifications synced with `src/themes/`. Direct edits to cloud Figma (`f53Qk1UAclla7VSFOQDTRv`) remain blocked without an authenticated Figma plugin.
- **Blender Scripts ([blender/](file:///d:/sentinal%20ai/frontend/blender/README.md)):** Executable `bpy` generators for workstation/character, logo, gateway, Hindsight memory, and all 6 simulation `.blend`/`.glb` scenes; binary export requires installing Blender 4.0+ locally.
- **Dependency Advisories (`npm audit`):** `npm audit --omit=dev` reports **0** runtime browser vulnerabilities. The 6 findings under `npm audit` belong solely to dev/test packages (`esbuild`, `vite`, `vite-node`, `@vitest/mocker`, `vitest`, `tinypool`), whose remediation requires breaking major upgrades (`vite@8` / `vitest@5`). Until an upstream coordinated major upgrade is scheduled, keep Vite dev servers bound to `localhost` (never `--host 0.0.0.0` on untrusted networks) and run Vitest only in trusted local/CI environments.
