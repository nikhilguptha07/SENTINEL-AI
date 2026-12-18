export {
  SIMULATION_SCENARIOS,
  type SimulationPhase,
  type SimulationScenario,
  type SimulationScenarioId,
} from "@/features/simulation-lab/scenarios";
export { SimulationLabPage } from "@/features/simulation-lab/SimulationLabPage";

export const SIMULATION_LAB_SCENARIOS = [
  "phishing",
  "brute_force",
  "malware",
  "account_compromise",
  "data_breach",
  "ddos",
] as const;
