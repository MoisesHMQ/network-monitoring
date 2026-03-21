import { api } from "./api";

type DashboardMetricRaw = {
  account_id: number;
  service: string;
  metric_name: string;
  value: number;
  timestamp: string;
};

type DashboardResponseRaw = {
  generated_at: string;
  latest_metrics: DashboardMetricRaw[];
  timeline: DashboardMetricRaw[];
};

type MetricKey = "cpu" | "requests" | "latency";

const metricConfig: Record<
  MetricKey,
  {
    label: string;
    matchers: RegExp[];
    formatter: (value: number | null) => string;
  }
> = {
  cpu: {
    label: "CPU",
    matchers: [/cpu/i],
    formatter: (value) => (value === null ? "--" : `${value.toFixed(2)}%`),
  },
  requests: {
    label: "Requests",
    matchers: [/request/i, /count/i],
    formatter: (value) => (value === null ? "--" : Math.round(value).toLocaleString("pt-BR")),
  },
  latency: {
    label: "Latência",
    matchers: [/latency/i, /response/i],
    formatter: (value) => (value === null ? "--" : `${value.toFixed(2)} ms`),
  },
};

const formatterDateTime = new Intl.DateTimeFormat("pt-BR", {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  day: "2-digit",
  month: "2-digit",
});

const formatterTime = new Intl.DateTimeFormat("pt-BR", {
  hour: "2-digit",
  minute: "2-digit",
});

function identifyMetricKey(metricName: string): MetricKey | null {
  const normalizedName = metricName.trim();
  const key = (Object.keys(metricConfig) as MetricKey[]).find((configKey) =>
    metricConfig[configKey].matchers.some((matcher) => matcher.test(normalizedName))
  );

  return key ?? null;
}

function formatTimestamp(dateInput: string): string {
  const date = new Date(dateInput);
  if (Number.isNaN(date.getTime())) return "--";
  return formatterDateTime.format(date);
}

function formatTime(dateInput: string): string {
  const date = new Date(dateInput);
  if (Number.isNaN(date.getTime())) return "--:--";
  return formatterTime.format(date);
}

export type DashboardSummaryMetric = {
  key: MetricKey;
  label: string;
  value: number | null;
  formattedValue: string;
  lastTimestampLabel: string;
};

export type DashboardTimelinePoint = {
  label: string;
  cpu: number | null;
  requests: number | null;
  latency: number | null;
  timestamp: string;
};

export type DashboardMetricsData = {
  generatedAtLabel: string;
  summary: DashboardSummaryMetric[];
  timeline: DashboardTimelinePoint[];
};

function buildSummary(latestMetrics: DashboardMetricRaw[]): DashboardSummaryMetric[] {
  const newestByKey: Partial<Record<MetricKey, DashboardMetricRaw>> = {};

  for (const item of latestMetrics) {
    const key = identifyMetricKey(item.metric_name);
    if (!key) continue;

    const existing = newestByKey[key];
    if (!existing || new Date(item.timestamp) > new Date(existing.timestamp)) {
      newestByKey[key] = item;
    }
  }

  return (Object.keys(metricConfig) as MetricKey[]).map((key) => {
    const metric = newestByKey[key];
    return {
      key,
      label: metricConfig[key].label,
      value: metric?.value ?? null,
      formattedValue: metricConfig[key].formatter(metric?.value ?? null),
      lastTimestampLabel: metric ? formatTimestamp(metric.timestamp) : "--",
    };
  });
}

function buildTimeline(points: DashboardMetricRaw[]): DashboardTimelinePoint[] {
  const grouped = new Map<string, DashboardTimelinePoint>();

  for (const item of points) {
    const key = identifyMetricKey(item.metric_name);
    if (!key) continue;

    const bucket = item.timestamp;
    const existing = grouped.get(bucket) ?? {
      label: formatTime(item.timestamp),
      timestamp: item.timestamp,
      cpu: null,
      requests: null,
      latency: null,
    };

    existing[key] = item.value;
    grouped.set(bucket, existing);
  }

  return [...grouped.values()]
    .sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime())
    .slice(-48);
}

export async function getDashboardMetrics(): Promise<DashboardMetricsData> {
  const { data } = await api.get<DashboardResponseRaw>("/metrics/dashboard");

  return {
    generatedAtLabel: formatTimestamp(data.generated_at),
    summary: buildSummary(data.latest_metrics ?? []),
    timeline: buildTimeline(data.timeline ?? []),
  };
}
