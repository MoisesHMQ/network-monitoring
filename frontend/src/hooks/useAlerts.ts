import { useCallback, useEffect, useMemo, useState } from "react";
import { AxiosError } from "axios";
import { getAlerts } from "../services/alerts";
import type { AlertItemData } from "../services/alerts";

type UseAlertsState = {
  alerts: AlertItemData[];
  loading: boolean;
  error: string | null;
  isEmpty: boolean;
  refresh: () => Promise<void>;
};

function parseError(error: unknown): string {
  if (error instanceof AxiosError) {
    if (error.response) return `API retornou erro ${error.response.status}.`;
    if (error.code === "ECONNABORTED") return "Tempo limite ao carregar alertas.";
    return "Não foi possível conectar em http://localhost:8000.";
  }
  return "Erro inesperado ao carregar alertas.";
}

export function useAlerts(): UseAlertsState {
  const [alerts, setAlerts] = useState<AlertItemData[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchAlerts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getAlerts();
      setAlerts(data);
    } catch (requestError) {
      setError(parseError(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAlerts();
  }, [fetchAlerts]);

  const isEmpty = useMemo(() => !loading && !error && alerts.length === 0, [alerts, error, loading]);

  return {
    alerts,
    loading,
    error,
    isEmpty,
    refresh: fetchAlerts,
  };
}
