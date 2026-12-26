import { RefreshCw } from "lucide-react";

import { DocumentItem } from "@/components/documents/DocumentItem";
import { EmptyLibraryState } from "@/components/documents/EmptyLibraryState";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

export function DocumentLibrary({
  documents,
  loading,
  error,
  indexIssues,
  selectedDocumentIds,
  onToggleDocument,
  onClearSelection,
  onRefresh,
  onUpload,
}: {
  documents: Array<import("@/types/api").DocumentRecord>;
  loading: boolean;
  error: string | null;
  indexIssues: Record<string, string>;
  selectedDocumentIds: string[];
  onToggleDocument: (documentId: string) => void;
  onClearSelection: () => void;
  onRefresh: () => void;
  onUpload: () => void;
}) {
  return (
    <section aria-label="Document library" className="space-y-1.5">
      <div className="flex items-center justify-between px-2">
        <h2 className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
          Library{!loading && !error ? ` (${documents.length})` : ""}
        </h2>
        <div className="flex items-center gap-1">
          {selectedDocumentIds.length > 0 && (
            <Button
              type="button"
              variant="ghost"
              size="xs"
              onClick={onClearSelection}
              className="h-5 px-1.5 text-[11px]"
            >
              All docs
            </Button>
          )}
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            aria-label="Refresh document library"
            onClick={onRefresh}
          >
            <RefreshCw />
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="space-y-2 px-2 py-1">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      ) : error ? (
        <div className="rounded-md border border-destructive/30 bg-destructive/5 p-2.5 text-[11px] text-destructive">
          <p>{error}</p>
          <Button
            type="button"
            variant="ghost"
            size="xs"
            className="mt-1 h-6 px-1.5 text-destructive"
            onClick={onRefresh}
          >
            Retry
          </Button>
        </div>
      ) : documents.length === 0 ? (
        <div className="px-1">
          <EmptyLibraryState onUpload={onUpload} />
        </div>
      ) : (
        <div className="max-h-[38vh] space-y-0.5 overflow-y-auto pr-0.5">
          {documents.map((doc) => (
            <DocumentItem
              key={doc.document_id}
              document={doc}
              checked={selectedDocumentIds.includes(doc.document_id)}
              indexIssue={indexIssues[doc.document_id]}
              onToggle={() => onToggleDocument(doc.document_id)}
            />
          ))}
        </div>
      )}
    </section>
  );
}
