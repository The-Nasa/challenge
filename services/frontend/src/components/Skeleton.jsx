export function SkeletonCard() {
  return (
    <div className="tw-card overflow-hidden animate-pulse">
      <div className="h-44 bg-stone-200" />
      <div className="p-5 space-y-3">
        <div className="flex justify-between gap-2">
          <div className="h-5 w-20 bg-stone-200 rounded-full" />
          <div className="h-5 w-16 bg-stone-200 rounded-full" />
        </div>
        <div className="h-6 w-3/4 bg-stone-200 rounded-lg" />
        <div className="h-4 w-1/2 bg-stone-200 rounded-lg" />
        <div className="h-2 w-full bg-stone-200 rounded-full mt-4" />
        <div className="flex justify-between items-center pt-3">
          <div className="h-6 w-24 bg-stone-200 rounded-lg" />
          <div className="h-10 w-28 bg-stone-200 rounded-xl" />
        </div>
      </div>
    </div>
  );
}

export function SkeletonKpiGrid({ count = 6 }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="tw-card p-5 animate-pulse space-y-3">
          <div className="flex justify-between">
            <div className="h-4 w-28 bg-stone-200 rounded" />
            <div className="h-9 w-9 bg-stone-200 rounded-xl" />
          </div>
          <div className="h-8 w-36 bg-stone-200 rounded-lg" />
          <div className="h-3 w-24 bg-stone-200 rounded" />
        </div>
      ))}
    </div>
  );
}

export function SkeletonTable({ rows = 5 }) {
  return (
    <div className="tw-card overflow-hidden animate-pulse">
      <div className="h-12 bg-stone-100 border-b border-stone-200" />
      <div className="divide-y divide-stone-100">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="p-4 flex items-center gap-4">
            <div className="h-4 w-24 bg-stone-200 rounded" />
            <div className="h-4 flex-1 bg-stone-200 rounded" />
            <div className="h-6 w-20 bg-stone-200 rounded-full" />
            <div className="h-8 w-24 bg-stone-200 rounded-lg" />
          </div>
        ))}
      </div>
    </div>
  );
}
