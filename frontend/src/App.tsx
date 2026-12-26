import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { SettingsProvider } from "@/hooks/useSettings";
import { ThemeProvider } from "@/hooks/useTheme";

export default function App() {
  return (
    <ThemeProvider>
      <SettingsProvider>
        <WorkspaceShell />
      </SettingsProvider>
    </ThemeProvider>
  );
}
