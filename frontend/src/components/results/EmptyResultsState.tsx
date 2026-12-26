import { SearchX } from "lucide-react";

import { Button } from "@/components/ui/button";

export function EmptyResultsState({
  hasFilter,
  onClearFilter,
}: {
  hasFilter: boolean;
  onClearFilter: () => void;
}) {
  return (
    <div className="rounded-xl border border-dashed p-8 text-center">
      <SearchX className="mx-auto size-6 text-muted-foreground" aria-hidden="true" />
      <h3 className="mt-3 text-sm font-medium">No matching passages</h3>
      <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-muted-foreground">
        Try different wording, increase the number of results, or search across all
        documents.
      </p>
      {hasFilter && (
        <Button
          type="button"
          variant="outline"
          size="xs"
          className="mt-4"
          onClick={onClearFilter}
        >
          Clear document filter
        </Button>
      )}
    </div>
  );
}
