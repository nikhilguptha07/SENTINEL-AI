import type { SoundCue } from "@/services/soundEngine";
import type { Severity } from "@/types/api";

export type SimulationScenarioId =
  | "phishing"
  | "brute_force"
  | "malware"
  | "account_compromise"
  | "data_breach"
  | "ddos";

export type SimulationPhase =
  | "idle"
  | "attack"
  | "analysis"
  | "awaiting_approval"
  | "contained"
  | "recovered";

export interface SimulationScenario {
  id: SimulationScenarioId;
  code: string;
  title: string;
  subtitle: string;
  durationSec: number;
  defaultSeverity: Extract<Severity, "critical" | "high" | "medium">;
  soundCue: SoundCue;
  description: string;
  logs: string[];
  aiSummary: string;
  recommendedAction: string;
  approvalActionLabel: string;
  recoverySummary: string;
}

export const SIMULATION_SCENARIOS: SimulationScenario[] = [
  {
    id: "phishing",
    code: "SIM-01",
    title: "Phishing — The Digital Trap",
    subtitle: "Simulated malicious notification click & credential lure",
    durationSec: 5.5,
    defaultSeverity: "high",
    soundCue: "simPhishing",
    description:
      "Models a deceptive security update notification clicked inside a synthetic workstation session, followed by AI triage and admin-gated mail quarantine.",
    logs: [
      "[00.0s] Synthetic user mailbox receives spoofed SSO verification alert.",
      "[01.4s] Simulated click opens fake OAuth consent redirect (sandboxed).",
      "[02.8s] SENTINEL detects domain mismatch & anomalous token scope request.",
      "[04.1s] High-risk action queued: Revoke OAuth grant & quarantine lure thread.",
    ],
    aiSummary:
      "Detected lookalike OAuth consent lure targeting synthetic analyst inbox. Recommend revoking issued sandbox token and quarantining sender domain.",
    recommendedAction: "Revoke sandboxed OAuth grant and block spoofed sender domain.",
    approvalActionLabel: "Approve Simulated OAuth Revocation",
    recoverySummary:
      "Sandboxed OAuth token invalidated and deceptive message isolated; workstation session clean.",
  },
  {
    id: "brute_force",
    code: "SIM-02",
    title: "Brute Force — The Digital Break-in",
    subtitle: "Synthetic rapid credential spray against digital security lock",
    durationSec: 5.0,
    defaultSeverity: "high",
    soundCue: "simBruteForce",
    description:
      "Visualizes synthetic failed login bursts hammering a digital authentication lock before anomaly throttling isolates the source.",
    logs: [
      "[00.0s] Auth gateway lock receiving normal baseline traffic.",
      "[01.2s] Burst of 42 synthetic failed login pulses from mock IP 198.51.100.77.",
      "[02.7s] Anomaly threshold exceeded: credential stuffing pattern detected.",
      "[03.9s] Waiting on Admin approval to enforce simulated IP block & lockout.",
    ],
    aiSummary:
      "High-velocity failed authentication attempts matching credential-stuffing signature from synthetic test origin.",
    recommendedAction: "Apply adaptive rate-limit and block synthetic source IP range.",
    approvalActionLabel: "Approve Simulated IP Quarantine",
    recoverySummary:
      "Simulated source IP blocked; failed login pulses dropped to zero on authentication lock.",
  },
  {
    id: "malware",
    code: "SIM-03",
    title: "Malware — The Infection",
    subtitle: "Lateral propagation across a 3D node network & host isolation",
    durationSec: 6.0,
    defaultSeverity: "critical",
    soundCue: "simMalware",
    description:
      "Simulates one compromised node inside a synthetic 5-node mesh attempting lateral SMB scans until contained behind an isolation barrier.",
    logs: [
      "[00.0s] 5-node synthetic workstation mesh operating normally.",
      "[01.5s] Node-03 flags unsigned binary execution (mock sample hash).",
      "[03.0s] Lateral probe arcs target Node-01 and Node-04.",
      "[04.3s] High-risk isolation barrier requires administrator confirmation.",
    ],
    aiSummary:
      "Suspicious unsigned payload behavior observed on synthetic host Node-03 with lateral port probing.",
    recommendedAction: "Quarantine synthetic Node-03 from east-west mesh traffic.",
    approvalActionLabel: "Approve Simulated Host Isolation",
    recoverySummary:
      "Containment barrier isolated Node-03 cleanly; remaining 4 mesh nodes verified healthy.",
  },
  {
    id: "account_compromise",
    code: "SIM-04",
    title: "Account Compromise — Identity Under Attack",
    subtitle: "Holographic identity core vs unauthorized session takeover",
    durationSec: 5.5,
    defaultSeverity: "critical",
    soundCue: "simAccountCompromise",
    description:
      "Displays a holographic user identity encountering an anomalous concurrent session until approved token termination restores legitimate state.",
    logs: [
      "[00.0s] Holographic operator identity verified on primary region.",
      "[01.5s] Unauthorized concurrent session spawns from anomalous ASN (mock).",
      "[03.0s] Impossible-travel telemetry flags active hijack attempt.",
      "[04.2s] Awaiting Admin approval to terminate rogue session token.",
    ],
    aiSummary:
      "Concurrent session fingerprint mismatch indicates synthetic session hijacking on operator identity.",
    recommendedAction: "Terminate unauthorized session and rotate refresh tokens.",
    approvalActionLabel: "Approve Simulated Session Termination",
    recoverySummary:
      "Rogue session terminated cleanly; primary holographic identity restored.",
  },
  {
    id: "data_breach",
    code: "SIM-05",
    title: "Data Breach — The Escaping Data",
    subtitle: "Abnormal outbound data-cube exfiltration & containment dome",
    durationSec: 6.0,
    defaultSeverity: "critical",
    soundCue: "simDataBreach",
    description:
      "Models a 3D storage server suddenly emitting unauthorized outbound data cubes until an approved egress containment dome seals the leak.",
    logs: [
      "[00.0s] Storage cluster egress nominal inside synthetic sandbox.",
      "[01.6s] Bulk outbound data cubes detected leaving archive bucket.",
      "[03.1s] Egress volume anomaly exceeds 8x historical baseline.",
      "[04.4s] Admin confirmation required to drop unauthorized egress tunnel.",
    ],
    aiSummary:
      "Unusual high-throughput outbound data stream detected on synthetic storage server outside backup window.",
    recommendedAction: "Seal unauthorized egress route and revoke temporary presigned token.",
    approvalActionLabel: "Approve Simulated Egress Lock",
    recoverySummary:
      "Containment dome engaged; unauthorized outbound data cubes halted cleanly.",
  },
  {
    id: "ddos",
    code: "SIM-06",
    title: "DDoS — The Digital Storm",
    subtitle: "Synthetic traffic particle flood & scrubbing mitigation",
    durationSec: 6.5,
    defaultSeverity: "high",
    soundCue: "simDdos",
    description:
      "Visualizes an escalating synthetic particle flood overwhelming an edge server until traffic scrubbing restores steady-state availability.",
    logs: [
      "[00.0s] Edge ingress server handling nominal synthetic requests.",
      "[01.8s] Traffic particle volume surges 12x with SYN flood pattern.",
      "[03.4s] Server queue saturation & HTTP 503 overload warning active.",
      "[04.6s] Awaiting Admin confirmation to enable simulated scrubbing ring.",
    ],
    aiSummary:
      "Volumetric synthetic packet flood saturating edge server worker threads.",
    recommendedAction: "Activate simulated edge traffic scrubbing and SYN cookie enforcement.",
    approvalActionLabel: "Approve Simulated Traffic Scrubbing",
    recoverySummary:
      "Scrubbing ring filtered malicious synthetic packets; edge server returned to green availability.",
  },
];
