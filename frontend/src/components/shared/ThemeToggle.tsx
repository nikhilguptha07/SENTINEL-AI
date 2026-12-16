import { Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useThemeStore } from "@/stores/useThemeStore";

export function ThemeToggle() {
  const theme = useThemeStore((state) => state.theme);
  const toggleTheme = useThemeStore((state) => state.toggleTheme);

  const isDark = theme === "dark";

  return (
    <Button
      type="button"
      variant="outline"
      size="sm"
      onClick={toggleTheme}
      aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
      title={isDark ? "Switch to light theme" : "Switch to dark theme"}
      className="gap-2"
    >
      {isDark ? (
        <Sun className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
      ) : (
        <Moon className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
      )}
      <span>{isDark ? "Light Mode" : "Dark Mode"}</span>
    </Button>
  );
}
