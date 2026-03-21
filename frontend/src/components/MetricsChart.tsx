import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DashboardTimelinePoint } from "../services/metrics";

type MetricsChartProps = {
  data: DashboardTimelinePoint[];
};

export function MetricsChart({ data }: MetricsChartProps) {
  return (
    <div className="h-[320px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#6b7280" strokeOpacity={0.2} />
          <XAxis dataKey="label" tick={{ fill: "#9ca3af", fontSize: 12 }} tickLine={false} />
          <YAxis tick={{ fill: "#9ca3af", fontSize: 12 }} tickLine={false} axisLine={false} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#111827",
              border: "none",
              borderRadius: 12,
              color: "#f9fafb",
            }}
            labelStyle={{ color: "#e5e7eb" }}
          />
          <Legend />
          <Line type="monotone" dataKey="cpu" name="CPU" stroke="#374151" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="requests" name="Requests" stroke="#6b7280" strokeWidth={2} dot={false} />
          <Line type="monotone" dataKey="latency" name="Latência" stroke="#9ca3af" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
