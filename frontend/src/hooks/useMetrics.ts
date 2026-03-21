import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AxiosError } from "axios";
import { getDashboardMetrics } from "../services/metrics";
import type { DashboardMetricsData } from "../services/metrics";

type UseMetricsParams = {
  refreshMs?: number;
};

type UseMetricsResult = {
  data: DashboardMetricsData | null;
  loading: boolean;
  refreshing: boolean;
  error: string | null;
  isEmpty: boolean;
  refresh: () => Promise<void>;
};

function parseRequestError(error: unknown): string {
  if (error instanceof AxiosError) {
    if (error.response) {
      return `API retornou erro ${error.response.status}.`;
    }

    if (error.code === "ECONNABORTED") {
      return "Tempo limite atingido ao consultar métricas.";
    }

    return "Não foi possível conectar em http://localhost:8000.";
  }

  return "Erro inesperado ao carregar métricas.";
}

export function useMetrics(params: UseMetricsParams = {}): UseMetricsResult {
  const { refreshMs = 30000 } = params;
  const [data, setData] = useState<DashboardMetricsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const firstLoadRef = useRef(true);

  const fetchMetrics = useCallback(async () => {
    if (firstLoadRef.current) {
      setLoading(true);
    } else {
      setRefreshing(true);
    }

    setError(null);

    try {
      const nextData = await getDashboardMetrics();
      setData(nextData);
    } catch (requestError) {
      setError(parseRequestError(requestError));
    } finally {
      setLoading(false);
      setRefreshing(false);
      firstLoadRef.current = false;
    }
  }, []);

  useEffect(() => {
    fetchMetrics();

    const intervalId = window.setInterval(() => {
      fetchMetrics();
    }, refreshMs);

    return () => {
      window.clearInterval(intervalId);
    };
  }, [fetchMetrics, refreshMs]);

  const isEmpty = useMemo(() => {
    if (!data) return false;
    const hasAtLeastOneSummaryValue = data.summary.some((metric) => metric.value !== null);
    return !hasAtLeastOneSummaryValue && data.timeline.length === 0;
  }, [data]);

  return {
    data,
    loading,
    refreshing,
    error,
    isEmpty,
    refresh: fetchMetrics,
  };
}
