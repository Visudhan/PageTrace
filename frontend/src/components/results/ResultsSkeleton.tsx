import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export function ResultsSkeleton({ count = 3 }: { count?: number }) {
  return (
    <div className="space-y-2.5" role="status" aria-label="Searching documents">
      {Array.from({ length: count }, (_, index) => (
        <Card key={index} className="space-y-3 p-4">
          <div className="flex items-center gap-3">
            <Skeleton className="size-6 rounded-md" />
            <Skeleton className="h-3.5 w-40" />
            <Skeleton className="ml-auto h-3.5 w-16" />
          </div>
          <div className="space-y-1.5">
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-5/6" />
          </div>
        </Card>
      ))}
      <span className="sr-only">Searching your documents…</span>
    </div>
  );
}
