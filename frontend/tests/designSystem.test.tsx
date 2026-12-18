import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { BrandMarkAnimated } from "../src/components/shared/BrandMarkAnimated";
import { BrandMarkStatic } from "../src/components/shared/BrandMarkStatic";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Dialog,
  FloatingGlassNav,
  FormField,
  GlassTabs,
  Input,
  NotificationToast,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "../src/components/ui";
import axios from "axios";
import { DesignSystemShowcase } from "../src/features/design-system";
import { SentinelApiError } from "../src/services/apiClient";
import { createSentinelHttpClient } from "../src/services/httpClient";
import { SentinelService } from "../src/services/sentinelService";

describe("Phase 02.1 Glassmorphism Design System & Production Safety", () => {
  it("renders separate static and animated S-shield brand mark variants", () => {
    const staticHtml = renderToStaticMarkup(<BrandMarkStatic size="md" />);
    const animatedHtml = renderToStaticMarkup(<BrandMarkAnimated size="lg" />);

    expect(staticHtml).toContain("<svg");
    expect(staticHtml).not.toContain("animate-neural-orbit");
    expect(animatedHtml).toContain("<svg");
    expect(animatedHtml).toContain("animate-neural-orbit");
    expect(animatedHtml).toContain("animate-shield-energy");
  });

  it("renders glass cards, buttons, tables, dialogs, navigation, and notifications", () => {
    const html = renderToStaticMarkup(
      <div>
        <FloatingGlassNav
          left={<span>SENTINEL AI</span>}
          right={<Button variant="holographic">Action</Button>}
        />
        <GlassTabs
          tabs={[
            { id: "a", label: "Alpha" },
            { id: "b", label: "Beta" },
          ]}
          value="a"
          onChange={() => {}}
        />
        <Card variant="holographic">
          <CardHeader>
            <CardTitle>Glass Card</CardTitle>
          </CardHeader>
          <CardContent>
            <FormField htmlFor="sample" label="Service" error="Required">
              <Input id="sample" />
            </FormField>
          </CardContent>
        </Card>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>ID</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow>
              <TableCell>ACT-401</TableCell>
            </TableRow>
          </TableBody>
        </Table>
        <NotificationToast intent="warning" title="Notice" message="Test alert" />
        <Dialog open onClose={() => {}} title="Approval Required" variant="danger">
          <span>Confirm containment</span>
        </Dialog>
      </div>,
    );

    expect(html).toContain("glass-holographic");
    expect(html).toContain("ACT-401");
    expect(html).toContain("Approval Required");
    expect(html).toContain("Test alert");
  });

  it("renders the interactive Design System Showcase cleanly", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <DesignSystemShowcase />
      </MemoryRouter>,
    );

    expect(html).toContain("From Incident to Intelligence.");
    expect(html).toContain("Reusable S-Shield Brand Marks");
    expect(html).toContain("60-30-10 Color Palette");
  });

  it("disables mock fallback cleanly when allowMockFallback is false (production safety)", async () => {
    const prodService = new SentinelService("http://127.0.0.1:59999", () => null, "auto", false);
    expect(prodService.getMode()).toBe("live");
    prodService.setMode("mock");
    expect(prodService.getMode()).toBe("live");
    await expect(prodService.getHealth()).rejects.toBeInstanceOf(SentinelApiError);
  });

  it("rejects non-SENTINEL HTML/JSON responses on the configured port and falls back safely", async () => {
    const originalAdapter = axios.defaults.adapter;
    axios.defaults.adapter = async (config) => {
      if (config.url === "/health") {
        return {
          data: { status: "ok" },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }
      return {
        data: "<!DOCTYPE html><html><body>Other Local App</body></html>",
        status: 200,
        statusText: "OK",
        headers: {},
        config,
      };
    };

    try {
      const httpClient = createSentinelHttpClient("http://localhost:8000", () => null);
      await expect(httpClient.get("/api/v1/incidents")).rejects.toMatchObject({
        status: 502,
        code: "INCOMPATIBLE_BACKEND",
      });

      const autoService = new SentinelService("http://localhost:8000", () => null, "auto", true);
      const healthAuto = await autoService.getHealth();
      expect(healthAuto.origin).toBe("mock_adapter");
      expect(healthAuto.fallbackWarning).toContain("Mock Demo Adapter");

      const listAuto = await autoService.listIncidents();
      expect(listAuto.origin).toBe("mock_adapter");
      expect(Array.isArray(listAuto.data.items)).toBe(true);

      const liveService = new SentinelService("http://localhost:8000", () => null, "live", false);
      await expect(liveService.getHealth()).rejects.toMatchObject({
        status: 502,
        code: "INCOMPATIBLE_BACKEND",
      });
      await expect(liveService.listIncidents()).rejects.toMatchObject({
        status: 502,
        code: "INCOMPATIBLE_BACKEND",
      });
    } finally {
      axios.defaults.adapter = originalAdapter;
    }
  });
});
