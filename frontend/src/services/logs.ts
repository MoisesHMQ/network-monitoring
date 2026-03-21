import { api } from "./api";

export type LogLevelFilter = "ALL" | "ERROR" | "WARNING";

type LogItemRaw = {
  log_group: string;
  log_stream: string;
  timestamp: string;
  message: string;
};

type LogsResponseRaw = {
  generated_at: string;
  count: number;
  items: LogItemRaw[];
};

export type LogQueryParams = {
  service: string;
  level: LogLevelFilter;
  minutes: number;
  limit: number;
};

export type LogItemData = {
  id: string;
  timestamp: string;
  timestampLabel: string;
  logGroup: string;
  logStream: string;
  message: string;
  level: LogLevelFilter;
};

const dateFormatter = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "medium",
});

function inferLogLevel(message: string): LogLevelFilter {
  const normalized = message.toUpperCase();
  if (normalized.includes("ERROR")) return "ERROR";
  if (normalized.includes("WARN")) return "WARNING";
  return "ALL";
}

function formatTimestamp(timestamp: string): string {
  const parsed = new Date(timestamp);
  if (Number.isNaN(parsed.getTime())) return "--";
  return dateFormatter.format(parsed);
}

export async function searchLogs(params: LogQueryParams): Promise<LogItemData[]> {
  const { data } = await api.get<LogsResponseRaw>("/logs", {
    params: {
      service: params.service,
      minutes: params.minutes,
      limit: params.limit,
      query: params.level === "ALL" ? undefined : params.level,
    },
  });

  const mapped = (data.items ?? []).map((item, index) => ({
    id: `${item.timestamp}-${index}`,
    timestamp: item.timestamp,
    timestampLabel: formatTimestamp(item.timestamp),
    logGroup: item.log_group,
    logStream: item.log_stream,
    message: item.message,
    level: inferLogLevel(item.message),
  }));

  if (params.level === "ALL") return mapped;
  return mapped.filter((item) => item.level === params.level);
}
