import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { HttpSentinelApiClient, SentinelApiError } from "../src/services/apiClient";
import { INCIDENT_B_ID } from "../src/services/mockApiAdapter";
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
    const service = new SentinelService("http://127.0.0.1:59999", () => null, "live");
    await expect(service.getHealth()).rejects.toBeInstanceOf(SentinelApiError);
  });

  it("falls back on HTTP 405 only when dev auto fallback is enabled", async () => {
    const spy = vi
      .spyOn(HttpSentinelApiClient.prototype, "compareDemo")
      .mockRejectedValue(new SentinelApiError("Method Not Allowed", 405, "HTTP_405"));

    const autoService = new SentinelService("http://localhost:8000", () => null, "auto", true);
    const fallbackResult = await autoService.compareDemo({
      incident_id: INCIDENT_B_ID,
      include_reflect: true,
    });
    expect(fallbackResult.origin).toBe("mock_adapter");

    const prodService = new SentinelService("http://localhost:8000", () => null, "auto", false);
    await expect(
      prodService.compareDemo({
        incident_id: INCIDENT_B_ID,
        include_reflect: true,
      }),
    ).rejects.toBeInstanceOf(SentinelApiError);

    spy.mockRestore();
  });

  it("renders the SENTINEL AI Landing Page cleanly at /", () => {
    const html = renderToStaticMarkup(<App initialPath="/" />);
    expect(html).toContain("SENTINEL");
    expect(html).toContain("From Incident to Intelligence");
    expect(html).toContain("Launch console");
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
