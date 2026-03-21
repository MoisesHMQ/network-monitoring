import { api } from "./api";

type AlertSeverity = "low" | "medium" | "critical";

type AlertItemRaw = {
  id: number;
  account_id: number;
  type: string;
  severity: string;
  message: string;
  created_at: string;
};

type AlertsResponseRaw = {
  items: AlertItemRaw[];
};

export type AlertItemData = {
  id: number;
  accountId: number;
  type: string;
  severity: AlertSeverity;
  severityLabel: string;
  message: string;
  createdAt: string;
  createdAtLabel: string;
};

const dateFormatter = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "medium",
});

function normalizeSeverity(rawSeverity: string): AlertSeverity {
  const normalized = rawSeverity.trim().toLowerCase();
  if (normalized.includes("critical") || normalized.includes("crit")) return "critical";
  if (normalized.includes("warning") || normalized.includes("medium") || normalized.includes("med")) {
    return "medium";
  }
  return "low";
}

function toSeverityLabel(severity: AlertSeverity): string {
  if (severity === "critical") return "Crítico";
  if (severity === "medium") return "Médio";
  return "Baixo";
}

function formatTimestamp(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "--";
  return dateFormatter.format(parsed);
}

export async function getAlerts(): Promise<AlertItemData[]> {
  const { data } = await api.get<AlertsResponseRaw>("/alerts");

  return (data.items ?? []).map((item) => {
    const severity = normalizeSeverity(item.severity);
    return {
      id: item.id,
      accountId: item.account_id,
      type: item.type,
      severity,
      severityLabel: toSeverityLabel(severity),
      message: item.message,
      createdAt: item.created_at,
      createdAtLabel: formatTimestamp(item.created_at),
    };
  });
}
