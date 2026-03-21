import type { AlertItemData } from "../services/alerts";

type AlertItemProps = {
  alert: AlertItemData;
};

function getSeverityClasses(severity: AlertItemData["severity"]): string {
  if (severity === "critical") {
    return "border-red-500 bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300";
  }
  if (severity === "medium") {
    return "border-amber-500 bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300";
  }
  return "border-emerald-500 bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300";
}

export function AlertItem({ alert }: AlertItemProps) {
  return (
    <article className="animate-fade-in-up rounded-xl border border-base-200 bg-white p-4 shadow-card transition-all dark:border-base-700 dark:bg-base-900">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-base-500 dark:text-base-400">
            {alert.type}
          </p>
          <p className="mt-2 text-base text-base-900 dark:text-base-100">{alert.message}</p>
        </div>

        <span
          className={`rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-wide ${getSeverityClasses(alert.severity)}`}
        >
          {alert.severityLabel}
        </span>
      </div>

      <div className="mt-4 flex flex-wrap gap-4 text-xs text-base-500 dark:text-base-400">
        <span>Conta #{alert.accountId}</span>
        <span>{alert.createdAtLabel}</span>
      </div>
    </article>
  );
}
