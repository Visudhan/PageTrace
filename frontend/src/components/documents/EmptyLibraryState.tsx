import { FileUp } from "lucide-react";

import { Button } from "@/components/ui/button";

export function EmptyLibraryState({ onUpload }: { onUpload: () => void }) {
  return (
    <div className="rounded-lg border border-dashed p-4 text-center">
      <FileUp className="mx-auto size-5 text-muted-foreground" aria-hidden="true" />
      <p className="mt-2 text-xs font-medium">No PDFs yet</p>
      <p className="mt-1 text-[11px] leading-relaxed text-muted-foreground">
        Upload a text-based PDF to start searching locally.
      </p>
      <Button type="button" variant="outline" size="xs" className="mt-3" onClick={onUpload}>
        Upload PDF
      </Button>
    </div>
  );
}
