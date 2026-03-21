import { useCallback, useMemo, useState } from "react";
import { AxiosError } from "axios";
import { searchLogs } from "../services/logs";
import type { LogItemData, LogLevelFilter } from "../services/logs";

type SearchLogsInput = {
  service: string;
  level: LogLevelFilter;
  minutes?: number;
  limit?: number;
};

type UseLogsResult = {
  logs: LogItemData[];
  loading: boolean;
  error: string | null;
  hasSearched: boolean;
  isEmpty: boolean;
  search: (input: SearchLogsInput) => Promise<void>;
};

function parseError(error: unknown): string {
  if (error instanceof AxiosError) {
    if (typeof error.response?.data?.detail === "string") return error.response.data.detail;
    if (error.response) return `API retornou erro ${error.response.status}.`;
    if (error.code === "ECONNABORTED") return "Tempo limite ao buscar logs.";
    return "Não foi possível conectar em http://localhost:8000.";
  }
  return "Erro inesperado ao buscar logs.";
}

export function useLogs(): UseLogsResult {
  const [logs, setLogs] = useState<LogItemData[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState<boolean>(false);

  const search = useCallback(async (input: SearchLogsInput) => {
    setLoading(true);
    setError(null);
    setHasSearched(true);

    try {
      const data = await searchLogs({
        service: input.service,
        level: input.level,
        minutes: input.minutes ?? 60,
        limit: input.limit ?? 200,
      });
      setLogs(data);
    } catch (requestError) {
      setError(parseError(requestError));
      setLogs([]);
    } finally {
      setLoading(false);
    }
  }, []);

  const isEmpty = useMemo(() => hasSearched && !loading && !error && logs.length === 0, [error, hasSearched, loading, logs]);

  return {
    logs,
    loading,
    error,
    hasSearched,
    isEmpty,
    search,
  };
}
