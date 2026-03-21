import { useState } from "react";
import { LogItem } from "../components/LogItem";
import { StatePanel } from "../components/StatePanel";
import { useLogs } from "../hooks/useLogs";
import type { LogLevelFilter } from "../services/logs";
import type { FormEvent } from "react";

const serviceOptions = ["lambda", "ec2", "ecs", "rds", "apigateway"];

export function LogsPage() {
  const [service, setService] = useState<string>("lambda");
  const [level, setLevel] = useState<LogLevelFilter>("ERROR");
  const { logs, loading, error, hasSearched, isEmpty, search } = useLogs();

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    await search({ service, level, minutes: 60, limit: 200 });
  };

  return (
    <section className="space-y-5">
      <header className="rounded-xl border border-base-200 bg-white px-5 py-4 shadow-card transition-colors dark:border-base-700 dark:bg-base-900">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-base-500 dark:text-base-400">
          Logs
        </p>
        <h2 className="mt-1 text-2xl font-semibold text-base-900 dark:text-base-100">
          Busca sob demanda de eventos
        </h2>
        <p className="mt-1 text-sm text-base-600 dark:text-base-400">
          Filtre por nível ERROR ou WARNING e consulte eventos em tempo real.
        </p>

        <form className="mt-4 flex flex-col gap-3 md:flex-row md:items-end" onSubmit={handleSubmit}>
          <label className="grid gap-1 text-sm text-base-700 dark:text-base-300">
            Serviço
            <select
              value={service}
              onChange={(event) => setService(event.target.value)}
              className="rounded-lg border border-base-300 bg-white px-3 py-2 text-sm dark:border-base-700 dark:bg-base-900 dark:text-base-200"
            >
              {serviceOptions.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>

          <label className="grid gap-1 text-sm text-base-700 dark:text-base-300">
            Nível
            <select
              value={level}
              onChange={(event) => setLevel(event.target.value as LogLevelFilter)}
              className="rounded-lg border border-base-300 bg-white px-3 py-2 text-sm dark:border-base-700 dark:bg-base-900 dark:text-base-200"
            >
              <option value="ERROR">ERROR</option>
              <option value="WARNING">WARNING</option>
            </select>
          </label>

          <button
            type="submit"
            className="rounded-lg bg-base-900 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-base-700 disabled:opacity-60 dark:bg-base-100 dark:text-base-900 dark:hover:bg-base-300"
            disabled={loading}
          >
            {loading ? "Buscando..." : "Buscar logs"}
          </button>
        </form>
      </header>

      {error ? (
        <StatePanel title="Falha ao buscar logs" description={error} />
      ) : null}

      {hasSearched && isEmpty ? (
        <StatePanel
          title="Nenhum evento encontrado"
          description="Não foram encontrados eventos para os filtros selecionados."
        />
      ) : null}

      {!hasSearched && !loading ? (
        <StatePanel
          title="Inicie uma busca"
          description="Selecione serviço e nível para carregar os eventos."
        />
      ) : null}

      {loading ? (
        <StatePanel
          title="Buscando eventos"
          description="Consultando CloudWatch via API para retornar os logs mais recentes."
        />
      ) : null}

      {!loading && !error && logs.length > 0 ? (
        <div className="grid gap-4">
          {logs.map((item) => (
            <LogItem key={item.id} item={item} />
          ))}
        </div>
      ) : null}
    </section>
  );
}
