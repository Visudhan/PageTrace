import { useEffect, useRef, useState } from "react";
import { Copy, Check } from "lucide-react";
import { Button } from "@/components/ui/button";

export function CopyPassageButton({ text }: { text: string }) {
  const [status, setStatus] = useState<"idle" | "copied" | "error">("idle");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  return <div className="flex flex-wrap items-center gap-2">
    <Button type="button" variant="ghost" size="sm" className="h-8 px-2 text-xs"
      title="Copy the original extracted passage"
      onClick={async () => {
        if (timer.current) clearTimeout(timer.current);
        try {
          await navigator.clipboard.writeText(text);
          setStatus("copied");
          timer.current = setTimeout(() => setStatus("idle"), 2000);
        } catch { setStatus("error"); }
      }}>
      {status === "copied" ? <Check /> : <Copy />}
      {status === "copied" ? "Copied" : "Copy Passage"}
    </Button>
    <span role="status" className="text-xs text-muted-foreground">
      {status === "error" ? "Copy unavailable. Select and copy the original text." : status === "copied" ? "Original text copied." : ""}
    </span>
  </div>;
}
