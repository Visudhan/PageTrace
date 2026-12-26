import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { FileText, X } from "lucide-react";

import { ExpandableSourceText } from "@/components/source/ExpandableSourceText";
import { RankMetrics } from "@/components/source/RankMetrics";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import type { SearchResponse, SearchResult } from "@/types/api";

const InspectionView = lazy(() => import("@/components/inspection/InspectionView"));

export function SourcePanelContent({
  result,
  response,
  latencyMs,
  showInspection,
  onClose,
}: {
  result: SearchResult;
  response: SearchResponse;
  latencyMs: number | null;
  showInspection: boolean;
  onClose: () => void;
}) {
  const [detailsOpen, setDetailsOpen] = useState(showInspection);
  useEffect(() => { setDetailsOpen(showInspection); }, [showInspection]);
  return (
    <div className="space-y-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            Selected source
          </p>
          <h2 className="mt-1 flex items-center gap-1.5 text-sm font-semibold">
            <FileText className="size-4 shrink-0 text-primary" aria-hidden="true" />
            <span className="break-words [overflow-wrap:anywhere]" title={result.filename}>
              {result.filename}
            </span>
          </h2>
          <p className="mt-0.5 text-xs text-muted-foreground tabular">
            Page {result.page} · chunk {result.position + 1}
          </p>
        </div>
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label="Close source panel"
          onClick={onClose}
        >
          <X />
        </Button>
      </div>

      <ExpandableSourceText key={result.chunk_id} text={result.text} />
      <details className="border-t pt-4" open={detailsOpen}
        onToggle={(event) => setDetailsOpen(event.currentTarget.open)}>
        <summary className="cursor-pointer rounded-sm text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring">
          Retrieval Details
        </summary>
        {detailsOpen && <div className="mt-4 space-y-4">
          <RankMetrics result={result} response={response} latencyMs={latencyMs} />
        <Suspense fallback={<Skeleton className="h-32 w-full" />}>
          <InspectionView response={response} latencyMs={latencyMs} />
        </Suspense>
        </div>}
      </details>
    </div>
  );
}

export function MobileSourceDialog({
  enabled,
  result,
  response,
  latencyMs,
  showInspection,
  onClose,
}: {
  enabled: boolean;
  result: SearchResult | null;
  response: SearchResponse | null;
  latencyMs: number | null;
  showInspection: boolean;
  onClose: () => void;
}) {
  const open = enabled && Boolean(result && response);
  const opener = useRef<HTMLElement | null>(null);
  return (
    <Dialog open={open} onOpenChange={(next) => !next && onClose()}>
      <DialogContent showCloseButton={false}
        onOpenAutoFocus={() => { opener.current = document.activeElement as HTMLElement | null; }}
        onCloseAutoFocus={(event) => {
          if (opener.current?.isConnected) { event.preventDefault(); opener.current.focus(); }
        }}
        className="fixed top-0 right-0 left-auto block h-dvh w-full max-w-full translate-x-0 translate-y-0 overflow-y-auto rounded-none border-l p-5 sm:max-w-md">
        <DialogHeader className="sr-only">
          <DialogTitle>Selected source</DialogTitle>
          <DialogDescription>
            Source passage, rank provenance and retrieval metrics
          </DialogDescription>
        </DialogHeader>
        {result && response && (
          <SourcePanelContent
            result={result}
            response={response}
            latencyMs={latencyMs}
            showInspection={showInspection}
            onClose={onClose}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
