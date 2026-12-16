import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { SentinelApiError } from "../src/services/apiClient";
import { SentinelService } from "../src/services/sentinelService";

const SRC_FILES = import.meta.glob<string>("../src/**/*.{ts,tsx}", {
  query: "?raw",
  import: "default",
  eager: true,
});

describe("SentinelService fallback and frontend render checks", () => {
  it("falls back to MockSentinelApiClient in auto mode when backend is unreachable", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("ECONNREFUSED"));
    const service = new SentinelService("http://localhost:9999", () => null, "auto");

    const result = await service.getMetrics();
    expect(result.origin).toBe("mock_adapter");
    expect(result.fallbackWarning).toContain("Mock Demo Adapter");
    expect(result.data.total_incidents).toBeGreaterThan(0);

    fetchSpy.mockRestore();
  });

  it("propagates SentinelApiError in strict live mode", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("ECONNREFUSED"));
    const service = new SentinelService("http://localhost:9999", () => null, "live");

    await expect(service.getHealth()).rejects.toBeInstanceOf(SentinelApiError);
    fetchSpy.mockRestore();
  });

  it("renders the SENTINEL AI application shell without runtime errors", () => {
    const html = renderToStaticMarkup(<App />);
    expect(html).toContain("SENTINEL AI");
    expect(html).toContain("Incident Severity Distribution");
    expect(html).toContain("Memory ON / OFF");
  });

  it("never references privileged backend secret variable names in frontend/src", () => {
    const forbidden = ["SUPABASE_SERVICE_ROLE_KEY", "GROQ_API_KEY", "HINDSIGHT_API_KEY"];
    const fileEntries = Object.entries(SRC_FILES);
    expect(fileEntries.length).toBeGreaterThan(5);

    for (const [filePath, content] of fileEntries) {
      for (const secretName of forbidden) {
        expect(content, `${filePath} must not contain ${secretName}`).not.toContain(secretName);
      }
    }
  });
});
