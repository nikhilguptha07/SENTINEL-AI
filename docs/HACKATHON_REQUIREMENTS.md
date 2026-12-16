# HackWithHyderabad 4.0 Requirements & Deliverables

**Theme:** *AI Agents That Learn Using Hindsight*  
**Project:** **SENTINEL AI** — *Memory-Powered Intelligent Incident Response Agent*

---

## 1. Official Technical Requirements

- **Hindsight by Vectorize (Mandatory):** https://hindsight.vectorize.io/ | https://github.com/vectorize-io/hindsight | https://ui.hindsight.vectorize.io/
- **Band AI Desktop (Mandatory for all participants):** Download and use https://www.band.ai
- **Persistent AI Memory:** Must clearly demonstrate memory retained across sessions and observable improvement from previous interactions and verified feedback.
- **Not a Generic Stateless Chatbot:** Application must provide structured workflow, traceable evidence, and Memory ON/OFF contrast.

---

## 2. Judging Criteria & How SENTINEL AI Scores

| Criterion | Weight | SENTINEL AI Alignment |
|---|---|---|
| **Innovation** | 30% | Moves beyond stateless log chat to organization-scoped incident memory with hypothesis vs verified-fact separation and failed-fix memory. |
| **Use of Hindsight Memory** | 25% | Central architecture around `retain`, `recall`, and `reflect`; explicit Memory ON vs OFF comparison; persistent learning across sessions. |
| **Technical Implementation** | 20% | Clean modular monorepo (`frontend/`, `backend/`, `memory/`, `database/`), typed Pydantic/TS contracts, RLS multi-tenancy, CI checks, error handling. |
| **User Experience** | 15% | Responsive SRE dashboard with clear severity visuals, memory evidence timeline, side-by-side comparison, and engineer feedback loop. |
| **Real-World Impact** | 10% | Solves recurring outage triage for DevOps/SRE/IT/SecOps teams with non-destructive remediation safety. |

---

## 3. Team Submission Deliverables Checklist

- [ ] **GitHub Repository (`https://github.com/nikhilguptha07/SENTINEL-AI`):** Clean, documented code across all four modules, passing CI checks, zero committed secrets. *(Confirm public visibility before final submission if required by organizers.)*
- [ ] **Working AI Agent:** Deployed or end-to-end runnable demo with live Groq (`openai/gpt-oss-120b`), Hindsight Cloud, and Supabase.
- [ ] **Demo Video:** End-to-end walkthrough showing Incident A -> feedback -> Incident B -> Memory ON vs OFF comparison.
- [ ] **Live Demonstration to Judges:** Prepared per `docs/DEMO_PLAN.md`.
- [ ] **Explanation of Hindsight Memory Usage:** Documented in `docs/MEMORY_DESIGN.md` and `README.md`.
- [ ] **Band AI Desktop Usage:** Verified across all four participants (`@nikhilguptha07`, `@kolaVenky123`, `@mnagarjuna303-ops`, `@suvarnarajukavadi-pixel`).
- [ ] **Individual Member Content Deliverables (ALL 4 Members — review the separate Official Content Guide before posting):**
  - **Nikhil (`@nikhilguptha07`):** [ ] Individual Article | [ ] Social Media Post | [ ] Individual Video
  - **Venky (`@kolaVenky123`):** [ ] Individual Article | [ ] Social Media Post | [ ] Individual Video
  - **Nagarjuna Manda (`@mnagarjuna303-ops`):** [ ] Individual Article | [ ] Social Media Post | [ ] Individual Video
  - **Suvarna Raju (`@suvarnarajukavadi-pixel`):** [ ] Individual Article | [ ] Social Media Post | [ ] Individual Video
