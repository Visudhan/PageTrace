import { useRef, useState } from "react";
import { FileUp, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";
import type { UploadDocumentResponse } from "@/types/api";

export function UploadDropZone({ uploading, onUpload, onComplete }: {
  uploading: boolean;
  onUpload: (file: File) => Promise<UploadDocumentResponse>;
  onComplete?: () => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const busy = useRef(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function submit(file?: File) {
    if (!file || uploading || busy.current) return;
    busy.current = true;
    setError(null);
    try { await onUpload(file); onComplete?.(); }
    catch (err) { setError(err instanceof Error ? err.message : "Upload failed."); }
    finally { busy.current = false; }
  }
  return <div className="space-y-3">
    <button type="button" disabled={uploading} aria-busy={uploading}
      aria-label="Drop a PDF here or press Enter to browse"
      onClick={() => input.current?.click()}
      onDragOver={(event) => { event.preventDefault(); if (!uploading) setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault(); setDragging(false);
        void submit(event.dataTransfer.files?.[0]);
      }}
      className={cn("flex w-full flex-col items-center rounded-xl border-2 border-dashed bg-card px-5 py-7 text-center transition-colors focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring disabled:opacity-70 sm:py-9",
        dragging ? "border-primary bg-accent" : "border-border hover:border-primary/60 hover:bg-accent/30")}>
      {uploading ? <Loader2 className="size-6 animate-spin text-primary" /> : <FileUp className="size-6 text-primary" />}
      <span className="mt-3 text-sm font-semibold">{uploading ? "Indexing PDF…" : "Drop a PDF here"}</span>
      <span className="mt-1 text-xs text-muted-foreground">{uploading ? "Preparing your document for search" : "or choose a file · PDF up to 10 MB"}</span>
    </button>
    <input ref={input} type="file" accept="application/pdf,.pdf" hidden
      aria-label="Choose PDF" disabled={uploading} onChange={(event) => {
        void submit(event.target.files?.[0]); event.target.value = "";
      }} />
    {error && <div role="alert" className="rounded-lg border border-destructive/40 p-3 text-left text-sm text-destructive">
      <p className="font-medium">Upload failed</p><p className="mt-1">{error}</p>
    </div>}
  </div>;
}
