import { AlertTriangle, FileText } from "lucide-react";

import { Checkbox } from "@/components/ui/checkbox";
import { cn } from "@/lib/utils";
import type { DocumentRecord } from "@/types/api";

export function DocumentItem({
  document,
  checked,
  indexIssue,
  onToggle,
}: {
  document: DocumentRecord;
  checked: boolean;
  indexIssue?: string;
  onToggle: () => void;
}) {
  const id = `doc-filter-${document.document_id}`;
  return (
    <div
      className={cn(
        "group flex items-start gap-2.5 rounded-md px-2 py-2 transition-colors hover:bg-accent/60",
        checked && "bg-accent/60"
      )}
    >
      <Checkbox
        id={id}
        checked={checked}
        onCheckedChange={onToggle}
        aria-label={`Filter search to ${document.filename}`}
        className="mt-0.5"
      />
      <label htmlFor={id} className="min-w-0 flex-1 cursor-pointer">
        <div className="flex items-center gap-1.5">
          <FileText className="size-3.5 shrink-0 text-muted-foreground" />
          <span className="truncate text-xs font-medium" title={document.filename}>
            {document.filename}
          </span>
        </div>
        <div className="mt-0.5 pl-5 text-[11px] text-muted-foreground tabular">
          {document.page_count} p · {document.chunk_count} chunks
          {document.empty_pages.length > 0 &&
            ` · ${document.empty_pages.length} empty p`}
        </div>
        {indexIssue && (
          <div
            className="mt-1 flex items-start gap-1 pl-5 text-[11px] text-warning"
            title={indexIssue}
          >
            <AlertTriangle className="mt-0.5 size-3 shrink-0" />
            <span>Not indexed: {indexIssue}</span>
          </div>
        )}
      </label>
    </div>
  );
}
