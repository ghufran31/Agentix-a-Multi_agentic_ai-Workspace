import { Skeleton } from "@/components/ui/Skeleton"

function TableSkeleton({ rows = 5, cols = 4 }) {
  return (
    <div className="rounded-xl border bg-card overflow-hidden">
      <div className="border-b bg-muted/30 h-10" />
      <div className="divide-y">
        {Array.from({ length: rows }).map((_, r) => (
          <div key={r} className="flex items-center gap-4 p-4">
            {Array.from({ length: cols }).map((_, c) => (
              <Skeleton key={c} className="h-4 flex-1" />
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}

function CardSkeleton() {
  return (
    <div className="rounded-xl border bg-card p-6 space-y-3">
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-3 w-2/3" />
      <Skeleton className="h-24 w-full" />
    </div>
  )
}

function LoadingSkeleton({ className = "" }) {
  return (
    <div className={`animate-pulse rounded-xl border bg-muted/40 ${className}`} />
  )
}

export { TableSkeleton, CardSkeleton, LoadingSkeleton }