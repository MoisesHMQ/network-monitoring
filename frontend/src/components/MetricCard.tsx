import type { DashboardSummaryMetric } from "../services/metrics";

type MetricCardProps = {
  metric: DashboardSummaryMetric;
};

export function MetricCard({ metric }: MetricCardProps) {
  return (
    <article className="animate-fade-in-up rounded-xl border border-base-200 bg-white p-5 shadow-card transition-all hover:-translate-y-0.5 dark:border-base-700 dark:bg-base-900">
      <p className="text-sm font-medium text-base-600 dark:text-base-400">{metric.label}</p>
      <p className="mt-3 text-3xl font-semibold text-base-900 dark:text-base-100">{metric.formattedValue}</p>
      <p className="mt-2 text-xs uppercase tracking-wide text-base-500 dark:text-base-500">
        Última coleta em {metric.lastTimestampLabel}
      </p>
    </article>
  );
}
