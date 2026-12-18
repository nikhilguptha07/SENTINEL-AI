# SENTINEL AI — Master Visual Overhaul V2 Design & Screen Specification

## 1. Figma Design Integration Status

- **Target Concept File:** `https://www.figma.com/design/f53Qk1UAclla7VSFOQDTRv`
- **Authenticated Figma Account (`whoami`):** `nikhilguptha07@gmail.com` (`Nikhil Guptha's team`, `team::1504730608851889673`, Starter plan, View seat)
- **Observed Blocker:** Calling `get_metadata` and `get_libraries` on `f53Qk1UAclla7VSFOQDTRv` via the Figma MCP server returned:
  `You've reached the Figma MCP tool call limit on the Starter plan` (`mcp_rate_limit_paywall`).
- **Resolution:** Live cloud Figma mutations remain blocked on the Starter plan quota; all eleven high-fidelity screen architectures, responsive grid rules, glassmorphism opacities, typography hierarchy, lighting rigs, and state matrices are authored deterministically below and in [design-tokens.json](file:///d:/sentinal%20ai/frontend/design-specs/design-tokens.json).

---

## 2. Visual System Rules (Apple-Level Restraint + Precision Cyber Operations)

- **60-30-10 Color Discipline:**
  - **Dark Theme (Default):** `#050608` deep cinematic vignette + `#08090B` primary background (`60%`), `#111318` / `#171A20` / `#1C1F26` layered machined gunmetal surfaces (`30%`), and crisp `#FF173D` primary crimson reserved solely for focal CTAs, critical risk markers, and subtle studio rim light (`<= 10%`, ambient radial glow capped at `16%` opacity).
  - **Light Theme & Cinematic Grading Rule:** Surrounding UI adopts `#FAFAFC` canvas, `#E8EBF0` / `#FFFFFF` elevated panels, `#15171C` text, and `#D90429` crimson accent. **Crucial:** 3D viewports (`CinematicStoryPlayer`, `HeroStoryCanvas`, `SecureGatewayCanvas`, `MemoryGraph3D`, `SimulationScene3D`) retain their dedicated `#0B0E14` calibrated dark studio backdrop and readable scrim overlays (`rgba(5, 6, 8, 0.84)`) even in Light Theme—preventing washed-out white text or flat white void backgrounds.
- **Anti-Template Standards:** No rainbow/pink/purple gradients, no glowing crimson outlines around every card, no identical 6-card grids, no heavy backdrop blur over dense log tables (`#111318` solid readability backing).

---

## 3. High-Fidelity Screen Composition Blueprint (All 11 Views)

1. **Fullscreen Cinematic Opening (`/` — `LOADING -> FULLSCREEN_PLAYING -> STORY_COMPLETED`):**
   - `100vw × 100vh` seamless dark studio stage (`ACESFilmicToneMapping`). Over-the-shoulder / 3/4 cinema camera frames a rigged realistic human operator seated at a dark desk operating a hinged laptop with warm desk-lamp key light, cyan UI screen bounce, realistic notification arrival, visible hand movement onto trackpad, security compromise warning glow, push through screen into an architectural Hindsight investigation topology, and evidence-backed stabilization.
2. **Docked Landing Composition (`/` — `DOCKING (1.15s) -> DOCKED`):**
   - Sticky floating glass navbar (`68px` height, `top: 16px`), asymmetrical editorial Hero (`7 col` narrative + Orbitron `clamp(2.35rem, 4.4vw, 4.35rem)` display title + CTAs on left; `5 col` independent procedural/GLB metallic `S` particle-to-shield emblem stage below the docked top-right `316×198px` mini-player clearance zone).
   - **Core Capabilities:** Asymmetric editorial Bento Grid (Featured Hero Card for **Hindsight Persistent Memory** spanning 2 columns × 2 rows, paired with clean hairline-bordered secondary cards).
   - **How It Works:** Connected horizontal progression track across all 8 closed-loop stages with live contract-vs-simulation badges and clean inspection drawer.
3. **Secure Gateway (`/auth`):**
   - Asymmetric split layout: `7 col` 3D **Mechanical Titanium Iris & Vault Door** (`IDLE`, `FOCUS`, `SUBMITTING`, `VERIFYING`, `SUCCESS` aperture disengagement + camera transit, `FAILURE` locked crimson clamp) beside `5 col` machined glass authentication console with honest Supabase / non-prod Demo Auth policy disclosures.
4. **Command Center Overview (`/dashboard`):**
   - `248px` (`74px` collapsed) quiet machined sidebar + Bento Overview featuring a hero **Operations & Active Critical Incident** spotlight (`7 col`), paired with **Hindsight Intelligence Signal** (`5 col`), refined Recharts area/bar panels (`#111318` clean backing), event timeline, and response queue.
5. **Incident Submission (`/incidents/new`):** Clean 2-column form (`7 col` structured metadata & sanitized log editor, `5 col` contract validator + auto-triage toggle).
6. **Incident Analysis (`/analysis`):** Focused multi-column investigation workspace separating Incident Evidence/Logs (`4 col`), AI Unverified Hypotheses vs Evidence Citations (`5 col`), and Risk-Gated Action Summary (`3 col`).
7. **Incident History (`/history`):** Unblurred high-contrast `#111318` dark / `#FFFFFF` light searchable table + Bento toggle.
8. **Hindsight Intelligence (`/memory`):** Cross-session verified outcome cards highlighting winning fixes separately from **Failed Fix Warnings**.
9. **Memory ON vs OFF Comparison (`/compare`):** Synchronized side-by-side comparison (`MEMORY OFF` monochromatic isolated node vs `HINDSIGHT MEMORY ON` connected `MemoryGraph3D` + clickable node inspector + Reflect synthesis).
10. **Hybrid Response Center (`/response`):** Preauthorized Read-Only execution lane vs High-Risk Admin Approval modal queue + live session Audit Table.
11. **Simulation Sandbox (`/simulations`) & Settings (`/settings`):** Asymmetric selector strip + flagship 3D stage per scenario (`Phishing`, `Brute Force`, `Malware`, `Account Compromise`, `Data Breach`, `DDoS`) with distinct Blender `.glb` + procedural architectures and synchronized stage logs / admin approval gates.

---

## 4. Interactive States & Accessibility Matrix

- **Cinematic States:** `LOADING` -> `FULLSCREEN_PLAYING` -> `STORY_COMPLETED` (`600ms` completion hold) -> `DOCKING` (`1.15s`, `power3.inOut`) -> `DOCKED` (`top: 84px, right: 20px, 316×198px` desktop; `bottom: 14px, right: 12px, 224×144px` mobile) <-> `REPLAYING` -> `CLOSED`.
- **Keyboard & Motion:** `Escape` skips fullscreen cleanly; `shouldReduceMotion()` or missing WebGL enters `DOCKED` 2D accessible storyboard immediately without blocking content. Audio remains muted by default until user gesture.
