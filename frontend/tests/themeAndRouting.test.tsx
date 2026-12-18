import { beforeEach, describe, expect, it } from "vitest";
import { useThemeStore } from "../src/stores/useThemeStore";
import { THEME_PALETTES } from "../src/themes/tokens";

describe("Theme state management and 60-30-10 design tokens", () => {
  beforeEach(() => {
    useThemeStore.setState({ theme: "dark" });
  });

  it("defaults to dark theme and switches cleanly between dark and light modes", () => {
    expect(useThemeStore.getState().theme).toBe("dark");

    useThemeStore.getState().toggleTheme();
    expect(useThemeStore.getState().theme).toBe("light");

    useThemeStore.getState().toggleTheme();
    expect(useThemeStore.getState().theme).toBe("dark");

    useThemeStore.getState().setTheme("light");
    expect(useThemeStore.getState().theme).toBe("light");
  });

  it("defines approved dark and light 60-30-10 hex color palettes", () => {
    expect(THEME_PALETTES.dark.background).toBe("#101114");
    expect(THEME_PALETTES.dark.surface).toBe("#202228");
    expect(THEME_PALETTES.dark.accent).toBe("#818CF8");
    expect(THEME_PALETTES.dark.textPrimary).toBe("#F4F5F7");
    expect(THEME_PALETTES.dark.textSecondary).toBe("#A1A7B3");

    expect(THEME_PALETTES.light.background).toBe("#F5F6F8");
    expect(THEME_PALETTES.light.surface).toBe("#FFFFFF");
    expect(THEME_PALETTES.light.accent).toBe("#4F46E5");
    expect(THEME_PALETTES.light.textPrimary).toBe("#17191F");
    expect(THEME_PALETTES.light.textSecondary).toBe("#505766");
  });
});
