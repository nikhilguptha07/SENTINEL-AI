export type ThemeMode = "dark" | "light";

export interface ThemePalette {
  mode: ThemeMode;
  background: string;
  secondaryBackground: string;
  deepShadow: string;
  elevatedBackground: string;
  surface: string;
  surfaceElevated: string;
  titanium: string;
  gunmetal: string;
  accent: string;
  buttonPrimary: string;
  accentForeground: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  borderSubtle: string;
  glassBg: string;
  glassBorder: string;
}

export const SEMANTIC_STATUS_COLORS = {
  dark: {
    critical: "#EF4444",
    high: "#F97316",
    medium: "#F59E0B",
    low: "#3B82F6",
    resolved: "#10B981",
  },
  light: {
    critical: "#DC2626",
    high: "#C2410C",
    medium: "#B45309",
    low: "#1D4ED8",
    resolved: "#047857",
  },
} as const;

/**
 * Titanium Intelligence Visual Identity (Final Design System).
 * Dark (default): #101114 canvas | #16171B secondary | #202228 surface | #292C33 elevated | #818CF8 accent | #4F46E5 CTA | #B8BEC9 titanium silver
 * Light:          #F5F6F8 canvas | #FFFFFF surface   | #E9EBF0 secondary | #4F46E5 accent/CTA | #17191F primary text
 */
export const THEME_PALETTES: Record<ThemeMode, ThemePalette> = {
  dark: {
    mode: "dark",
    background: "#101114",
    secondaryBackground: "#16171B",
    deepShadow: "#0B0C0E",
    elevatedBackground: "#292C33",
    surface: "#202228",
    surfaceElevated: "#292C33",
    titanium: "#B8BEC9",
    gunmetal: "#16171B",
    accent: "#818CF8",
    buttonPrimary: "#4F46E5",
    accentForeground: "#FFFFFF",
    textPrimary: "#F4F5F7",
    textSecondary: "#A1A7B3",
    textMuted: "#858B97",
    borderSubtle: "#30333A",
    glassBg: "rgba(32, 34, 40, 0.90)",
    glassBorder: "#30333A",
  },
  light: {
    mode: "light",
    background: "#F5F6F8",
    secondaryBackground: "#E9EBF0",
    deepShadow: "#E2E5EC",
    elevatedBackground: "#FFFFFF",
    surface: "#FFFFFF",
    surfaceElevated: "#E9EBF0",
    titanium: "#646D7E",
    gunmetal: "#E9EBF0",
    accent: "#4F46E5",
    buttonPrimary: "#4F46E5",
    accentForeground: "#FFFFFF",
    textPrimary: "#17191F",
    textSecondary: "#505766",
    textMuted: "#6B7280",
    borderSubtle: "#DCE0E7",
    glassBg: "rgba(255, 255, 255, 0.94)",
    glassBorder: "#DCE0E7",
  },
};

export const DESIGN_PROPORTIONS = {
  backgroundRatio: "60%",
  surfaceRatio: "30%",
  accentRatio: "10%",
} as const;
