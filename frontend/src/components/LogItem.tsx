import type { LogItemData } from "../services/logs";

type LogItemProps = {
  item: LogItemData;
};

function getLevelTag(level: LogItemData["level"]) {
  if (level === "ERROR") return "bg-red-100 text-red-700 dark:bg-red-950/40 dark:text-red-300";
  if (level === "WARNING") return "bg-amber-100 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300";
  return "bg-base-200 text-base-700 dark:bg-base-800 dark:text-base-300";
}

export function LogItem({ item }: LogItemProps) {
  return (
    <article className="animate-fade-in-up rounded-xl border border-base-200 bg-white p-4 shadow-card transition-all dark:border-base-700 dark:bg-base-900">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-semibold uppercase tracking-[0.16em] text-base-500 dark:text-base-400">
          {item.timestampLabel}
        </span>
        <span className={`rounded px-2 py-1 text-xs font-semibold ${getLevelTag(item.level)}`}>
          {item.level === "ALL" ? "INFO" : item.level}
        </span>
      </div>

      <p className="mt-3 whitespace-pre-wrap text-sm leading-relaxed text-base-900 dark:text-base-100">
        {item.message}
      </p>

      <div className="mt-4 grid gap-1 text-xs text-base-500 dark:text-base-400">
        <span>Grupo: {item.logGroup}</span>
        <span>Stream: {item.logStream}</span>
      </div>
    </article>
  );
}
