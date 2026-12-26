import { useState } from "react";
import { CopyPassageButton } from "@/components/source/CopyPassageButton";
import { formatPassage } from "@/lib/passage";

export function ExpandableSourceText({ text }: { text: string }) {
  const [original, setOriginal] = useState(false);
  const formatted = formatPassage(text);
  return <section className="space-y-3" aria-label="Source passage">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className="text-sm font-medium">Source passage</h3>
      <CopyPassageButton text={text} />
    </div>
    <label className="flex cursor-pointer items-center gap-2 text-xs text-muted-foreground">
      <input type="checkbox" checked={original} onChange={(event) => setOriginal(event.target.checked)}
        className="size-4 accent-primary" />
      Show original extracted passage
    </label>
    {formatted !== text && <p className="text-xs text-muted-foreground">
      {original ? "Original extraction, including PDF formatting artifacts." : "List markers and prose wrapping cleaned for reading."}
    </p>}
    <p className="whitespace-pre-wrap break-words text-sm leading-7 [overflow-wrap:anywhere]">{original ? text : formatted}</p>
  </section>;
}
