import { Settings as SettingsIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { useSettings } from "@/hooks/useSettings";
import { useTheme } from "@/hooks/useTheme";
import { MAX_TOP_K, MIN_TOP_K } from "@/lib/constants";
import type { ThemePreference } from "@/types/ui";

const K_OPTIONS = Array.from(
  { length: MAX_TOP_K - MIN_TOP_K + 1 },
  (_, index) => index + MIN_TOP_K
);

export function SettingsMenu({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { settings, updateSettings } = useSettings();
  const { theme, setTheme } = useTheme();

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button type="button" variant="ghost" size="sm" className="w-full justify-start gap-2 text-xs">
          <SettingsIcon />
          Settings
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Settings</DialogTitle>
          <DialogDescription>
            Local display preferences. No data leaves your machine.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4 py-1">
          <div className="flex items-center justify-between gap-4">
            <Label htmlFor="settings-theme" className="text-xs">Theme</Label>
            <Select
              value={theme}
              onValueChange={(value) => setTheme(value as ThemePreference)}
            >
              <SelectTrigger id="settings-theme" size="sm" className="w-32">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="light">Light</SelectItem>
                <SelectItem value="dark">Dark</SelectItem>
                <SelectItem value="system">System</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="flex items-center justify-between gap-4">
            <div className="space-y-0.5">
              <Label htmlFor="settings-history" className="text-xs">
                Persistent search history
              </Label>
              <p className="text-[11px] text-muted-foreground">
                Only questions and filters — no passages or filenames.
              </p>
            </div>
            <Switch
              id="settings-history"
              checked={settings.persistHistory}
              onCheckedChange={(persistHistory) => updateSettings({ persistHistory })}
            />
          </div>

          <div className="flex items-center justify-between gap-4">
            <Label htmlFor="settings-k" className="text-xs">Default result count</Label>
            <Select
              value={String(settings.defaultK)}
              onValueChange={(value) => updateSettings({ defaultK: Number(value) })}
            >
              <SelectTrigger id="settings-k" size="sm" className="w-20">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {K_OPTIONS.map((value) => (
                  <SelectItem key={value} value={String(value)}>{value}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex items-center justify-between gap-4">
            <Label htmlFor="settings-rerank" className="text-xs">
              Default re-ranking
            </Label>
            <Switch
              id="settings-rerank"
              checked={settings.defaultRerank}
              onCheckedChange={(defaultRerank) => updateSettings({ defaultRerank })}
            />
          </div>

          <div className="flex items-center justify-between gap-4">
            <div className="space-y-0.5">
              <Label htmlFor="settings-inspect" className="text-xs">
                Technical inspection panel
              </Label>
              <p className="text-[11px] text-muted-foreground">
                Original vs final ranking, distance and score.
              </p>
            </div>
            <Switch
              id="settings-inspect"
              checked={settings.showInspection}
              onCheckedChange={(showInspection) => updateSettings({ showInspection })}
            />
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
