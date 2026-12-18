import { beforeEach, describe, expect, it } from "vitest";
import { INCIDENT_B_ID, MockSentinelApiClient } from "../src/services/mockApiAdapter";

describe("MockSentinelApiClient contract and memory isolation", () => {
  let client: MockSentinelApiClient;

  beforeEach(() => {
    client = new MockSentinelApiClient();
  });

  it("bypasses Hindsight recall and evidence when memory_enabled is false", async () => {
    const offResult = await client.analyzeIncident(INCIDENT_B_ID, {
      memory_enabled: false,
      include_reflect: true,
    });

    expect(offResult.memory_enabled).toBe(false);
    expect(offResult.recalled_memories).toEqual([]);
    expect(offResult.evidence_references).toEqual([]);
    expect(offResult.root_cause_hypotheses.every((h) => h.is_verified === false)).toBe(true);
  });

  it("recalls Incident A verified fix and failed-fix warning when memory_enabled is true", async () => {
    const onResult = await client.analyzeIncident(INCIDENT_B_ID, {
      memory_enabled: true,
      include_reflect: true,
    });

    expect(onResult.memory_enabled).toBe(true);
    expect(onResult.recalled_memories.length).toBeGreaterThan(0);
    expect(onResult.recalled_memories[0].service_name).toBe("payment-service");
    expect(onResult.recalled_memories[0].failed_fixes?.length).toBeGreaterThan(0);
    expect(onResult.evidence_references.some((e) => e.type === "hindsight_recall")).toBe(true);
    expect(onResult.evidence_references.some((e) => e.type === "hindsight_reflect")).toBe(true);
    expect(onResult.root_cause_hypotheses.every((h) => h.is_verified === false)).toBe(true);
  });

  it("produces observable side-by-side differences in compareDemo", async () => {
    const comparison = await client.compareDemo({
      incident_id: INCIDENT_B_ID,
      include_reflect: true,
    });

    expect(comparison.without_memory.memory_enabled).toBe(false);
    expect(comparison.without_memory.recalled_memories).toEqual([]);
    expect(comparison.with_memory.memory_enabled).toBe(true);
    expect(comparison.observable_differences.recalled_memory_count).toBeGreaterThan(0);
    expect(comparison.observable_differences.had_reflection_insight).toBe(true);
    expect((comparison.linked_feedback ?? []).length).toBeGreaterThan(0);
  });

  it("learns from verified engineer feedback and recalls it on subsequent incidents", async () => {
    const first = await client.createIncident({
      organization_id: "550e8400-e29b-41d4-a716-446655440000",
      title: "Orders worker queue stalling on dead-letter retries",
      service_name: "orders-worker",
      environment: "production",
      description: "Retry consumer blocked by poisoned payload deserialization error.",
      error_logs: "ERROR ValueError: invalid decimal in order_total payload",
      reported_severity: "high",
    });

    const fb = await client.submitFeedback(first.incident_id, {
      outcome: "resolved",
      confirmed_root_cause: "Malformed legacy currency string blocked worker batch.",
      successful_fix: "Routed malformed payloads to quarantine topic and added schema guard.",
      failed_fixes: ["Increasing worker concurrency multiplied DLQ poison loops."],
      recommendation_helpful: true,
      retain_in_memory: true,
    });

    expect(fb.memory_retained).toBe(true);
    expect(fb.memory_reference_id).toBeTruthy();

    const second = await client.createIncident({
      organization_id: "550e8400-e29b-41d4-a716-446655440000",
      title: "Orders worker stalling again after batch import",
      service_name: "orders-worker",
      environment: "production",
      description: "Consumer lag surging with deserialization failures.",
      error_logs: "ERROR ValueError: invalid decimal in order_total payload",
      reported_severity: "high",
    });

    const analysis = await client.analyzeIncident(second.incident_id, {
      memory_enabled: true,
      include_reflect: true,
    });

    expect(analysis.recalled_memories.length).toBe(1);
    expect(analysis.recalled_memories[0].incident_ref).toBe(first.incident_id);
    expect(analysis.recalled_memories[0].failed_fixes?.[0]).toContain("concurrency");
  });
});
