import type { Session } from "@supabase/supabase-js";
import { describe, expect, it, vi } from "vitest";
import {
  buildSignUpMetadata,
  DEFAULT_DEMO_ORG_ID,
  resolveUserOrganizationFromSupabase,
  sessionToProfile,
} from "@/lib/supabase";

describe("Phase 4 Signup Organization Metadata & Tenant Isolation", () => {
  it("never attaches DEFAULT_DEMO_ORG_ID or is_demo=true on standard signups", () => {
    const metadata = buildSignUpMetadata({
      fullName: "Elena Vance",
      envOverride: { PROD: false, VITE_ENABLE_DEMO_AUTH: "true" },
    });

    expect(metadata.full_name).toBe("Elena Vance");
    expect(metadata.is_demo).toBe(false);
    expect(metadata.organization_id).toBeUndefined();
    expect(metadata.organization_name).toBeUndefined();

    const customOrgMeta = buildSignUpMetadata({
      fullName: "Marcus Chen",
      organizationName: "Acme Payments SRE",
      envOverride: { PROD: true, VITE_ENABLE_DEMO_AUTH: "false" },
    });

    expect(customOrgMeta.full_name).toBe("Marcus Chen");
    expect(customOrgMeta.organization_name).toBe("Acme Payments SRE");
    expect(customOrgMeta.organization_id).toBeUndefined();
    expect(customOrgMeta.is_demo).toBe(false);
  });

  it("refuses demo organization opt-in in production builds and permits it only in allowed dev mode", () => {
    const prodBlocked = buildSignUpMetadata({
      fullName: "Prod Operator",
      joinDemoOrg: true,
      envOverride: { PROD: true, VITE_ENABLE_DEMO_AUTH: "true" },
    });
    expect(prodBlocked.organization_id).toBeUndefined();
    expect(prodBlocked.is_demo).toBe(false);

    const devAllowed = buildSignUpMetadata({
      fullName: "Dev Tester",
      joinDemoOrg: true,
      envOverride: { PROD: false, VITE_ENABLE_DEMO_AUTH: "true" },
    });
    expect(devAllowed.organization_id).toBe(DEFAULT_DEMO_ORG_ID);
    expect(devAllowed.is_demo).toBe(true);
  });

  it("does not silently assign DEFAULT_DEMO_ORG_ID when session user_metadata lacks organization_id", () => {
    const sessionWithoutOrg = {
      access_token: "token-abc",
      user: {
        id: "user-123",
        email: "new.sre@company.io",
        user_metadata: {
          full_name: "New SRE",
          is_demo: false,
        },
      },
    } as unknown as Session;

    const profile = sessionToProfile(sessionWithoutOrg);
    expect(profile.organizationId).toBe("");
    expect(profile.organizationId).not.toBe(DEFAULT_DEMO_ORG_ID);
    expect(profile.organizationName).toBe("Personal Workspace");

    const sessionWithOrg = {
      access_token: "token-xyz",
      user: {
        id: "user-456",
        email: "owner@acme.io",
        user_metadata: {
          full_name: "Acme Owner",
          organization_id: "11111111-2222-3333-4444-555555555555",
          organization_name: "Acme Reliability",
        },
      },
    } as unknown as Session;

    const resolvedProfile = sessionToProfile(sessionWithOrg);
    expect(resolvedProfile.organizationId).toBe("11111111-2222-3333-4444-555555555555");
    expect(resolvedProfile.organizationName).toBe("Acme Reliability");
  });

  it("resolves user organization via RLS membership query prioritizing non-demo owned workspace", async () => {
    const limitMock = vi.fn().mockResolvedValue({
      data: [
        {
          organization_id: DEFAULT_DEMO_ORG_ID,
          role: "member",
          organizations: {
            id: DEFAULT_DEMO_ORG_ID,
            name: "SENTINEL Demo Organization",
            is_demo: true,
          },
        },
        {
          organization_id: "99999999-8888-7777-6666-555555555555",
          role: "owner",
          organizations: {
            id: "99999999-8888-7777-6666-555555555555",
            name: "Elena Private Org",
            is_demo: false,
          },
        },
      ],
      error: null,
    });
    const eqMock = vi.fn().mockReturnValue({ limit: limitMock });
    const selectMock = vi.fn().mockReturnValue({ eq: eqMock, limit: limitMock });
    const fromMock = vi.fn().mockReturnValue({ select: selectMock });

    const mockClient = { from: fromMock } as unknown as NonNullable<
      Parameters<typeof resolveUserOrganizationFromSupabase>[0]
    >;

    const resolved = await resolveUserOrganizationFromSupabase(mockClient, "user-123");
    expect(fromMock).toHaveBeenCalledWith("organization_members");
    expect(selectMock).toHaveBeenCalledWith(
      "organization_id, role, organizations(id, name, is_demo)",
    );
    expect(eqMock).toHaveBeenCalledWith("user_id", "user-123");
    expect(resolved).toEqual({
      organizationId: "99999999-8888-7777-6666-555555555555",
      organizationName: "Elena Private Org",
      isDemo: false,
      role: "owner",
    });

    const failingClient = {
      from: vi.fn().mockReturnValue({
        select: vi.fn().mockReturnValue({
          eq: vi.fn().mockReturnValue({
            limit: vi.fn().mockResolvedValue({ data: null, error: { message: "RLS denied" } }),
          }),
        }),
      }),
    } as unknown as NonNullable<Parameters<typeof resolveUserOrganizationFromSupabase>[0]>;
    await expect(resolveUserOrganizationFromSupabase(failingClient, "user-123")).resolves.toBeNull();
  });
});

describe("Phase D deterministic org pagination & UUID validation", () => {
  it("paginates beyond 10 organizations and deterministically selects the owned non-demo org", async () => {
    const { isUuid } = await import("@/lib/supabase");
    expect(isUuid(DEFAULT_DEMO_ORG_ID)).toBe(true);
    expect(isUuid("not-a-uuid")).toBe(false);

    const page1 = Array.from({ length: 100 }, (_, idx) => {
      const hex = idx.toString(16).padStart(12, "0");
      return {
        organization_id: `00000000-0000-4000-8000-${hex}`,
        role: "member",
        organizations: {
          id: `00000000-0000-4000-8000-${hex}`,
          name: `Demo Org ${idx}`,
          is_demo: true,
        },
      };
    });
    const ownedOrgId = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee";
    const page2 = [
      {
        organization_id: ownedOrgId,
        role: "owner",
        organizations: {
          id: ownedOrgId,
          name: "Elena Owned Org",
          is_demo: false,
        },
      },
    ];

    const rangeMock = vi.fn().mockImplementation(async (from: number) => ({
      data: from === 0 ? page1 : page2,
      error: null,
    }));
    const orderMock = vi.fn().mockReturnValue({ range: rangeMock });
    const eqMock = vi.fn().mockReturnValue({ order: orderMock });
    const selectMock = vi.fn().mockReturnValue({ eq: eqMock, order: orderMock });
    const fromMock = vi.fn().mockReturnValue({ select: selectMock });
    const mockClient = { from: fromMock } as unknown as NonNullable<
      Parameters<typeof resolveUserOrganizationFromSupabase>[0]
    >;

    const resolved = await resolveUserOrganizationFromSupabase(mockClient, "user-many-orgs");
    expect(orderMock).toHaveBeenCalledWith("organization_id", { ascending: true });
    expect(rangeMock).toHaveBeenCalledTimes(2);
    expect(rangeMock).toHaveBeenNthCalledWith(1, 0, 99);
    expect(rangeMock).toHaveBeenNthCalledWith(2, 100, 199);
    expect(resolved).toEqual({
      organizationId: ownedOrgId,
      organizationName: "Elena Owned Org",
      isDemo: false,
      role: "owner",
    });
  });

  it("handles legacy demo-only membership cleanly when no private org exists", async () => {
    const rangeMock = vi.fn().mockResolvedValue({
      data: [
        {
          organization_id: DEFAULT_DEMO_ORG_ID,
          role: "member",
          organizations: {
            id: DEFAULT_DEMO_ORG_ID,
            name: "SENTINEL Demo Organization",
            is_demo: true,
          },
        },
      ],
      error: null,
    });
    const orderMock = vi.fn().mockReturnValue({ range: rangeMock });
    const eqMock = vi.fn().mockReturnValue({ order: orderMock });
    const selectMock = vi.fn().mockReturnValue({ eq: eqMock, order: orderMock });
    const fromMock = vi.fn().mockReturnValue({ select: selectMock });
    const mockClient = { from: fromMock } as unknown as NonNullable<
      Parameters<typeof resolveUserOrganizationFromSupabase>[0]
    >;

    const resolved = await resolveUserOrganizationFromSupabase(mockClient, "legacy-user");
    expect(resolved).toEqual({
      organizationId: DEFAULT_DEMO_ORG_ID,
      organizationName: "SENTINEL Demo Organization",
      isDemo: true,
      role: "member",
    });
  });

  it("fails closed and warns when a later membership page errors instead of ranking incomplete results", async () => {
    const warnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});
    try {
      const page0 = Array.from({ length: 100 }, (_, idx) => {
        const hex = idx.toString(16).padStart(12, "0");
        return {
          organization_id: `00000000-0000-4000-8000-${hex}`,
          role: "member",
          organizations: {
            id: `00000000-0000-4000-8000-${hex}`,
            name: `Demo Org ${idx}`,
            is_demo: true,
          },
        };
      });
      const rangeMock = vi.fn().mockImplementation(async (from: number) =>
        from === 0 ? { data: page0, error: null } : { data: null, error: { message: "timeout" } },
      );
      const orderMock = vi.fn().mockReturnValue({ range: rangeMock });
      const eqMock = vi.fn().mockReturnValue({ order: orderMock });
      const selectMock = vi.fn().mockReturnValue({ eq: eqMock, order: orderMock });
      const mockClient = {
        from: vi.fn().mockReturnValue({ select: selectMock }),
      } as unknown as NonNullable<Parameters<typeof resolveUserOrganizationFromSupabase>[0]>;

      await expect(
        resolveUserOrganizationFromSupabase(mockClient, "user-page-error"),
      ).resolves.toBeNull();
      expect(rangeMock).toHaveBeenCalledTimes(2);
      expect(warnSpy).toHaveBeenCalledTimes(1);
    } finally {
      warnSpy.mockRestore();
    }
  });

  it("fails closed when organization membership pagination exceeds the maximum page cap", async () => {
    const warnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});
    try {
      const makePage = (offset: number) =>
        Array.from({ length: 100 }, (_, idx) => {
          const hex = (offset + idx).toString(16).padStart(12, "0");
          return {
            organization_id: `00000000-0000-4000-8000-${hex}`,
            role: "member",
            organizations: {
              id: `00000000-0000-4000-8000-${hex}`,
              name: `Org ${offset + idx}`,
              is_demo: true,
            },
          };
        });
      const rangeMock = vi
        .fn()
        .mockImplementation(async (from: number) => ({ data: makePage(from), error: null }));
      const orderMock = vi.fn().mockReturnValue({ range: rangeMock });
      const eqMock = vi.fn().mockReturnValue({ order: orderMock });
      const selectMock = vi.fn().mockReturnValue({ eq: eqMock, order: orderMock });
      const mockClient = {
        from: vi.fn().mockReturnValue({ select: selectMock }),
      } as unknown as NonNullable<Parameters<typeof resolveUserOrganizationFromSupabase>[0]>;

      await expect(
        resolveUserOrganizationFromSupabase(mockClient, "user-too-many-orgs"),
      ).resolves.toBeNull();
      expect(rangeMock).toHaveBeenCalledTimes(10);
      expect(warnSpy).toHaveBeenCalledTimes(1);
    } finally {
      warnSpy.mockRestore();
    }
  });
});
