import { MetricCard } from "../components/MetricCard";
import { MetricsChart } from "../components/MetricsChart";
import { StatePanel } from "../components/StatePanel";
import { useMetrics } from "../hooks/useMetrics";

export function DashboardPage() {
  const { data, loading, refreshing, error, isEmpty, refresh } = useMetrics({ refreshMs: 20000 });

  return (
    <section className="space-y-6">
      <header className="rounded-xl border border-base-200 bg-white px-5 py-4 shadow-card transition-colors dark:border-base-700 dark:bg-base-900">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-base-500 dark:text-base-400">
              Dashboard Principal
            </p>
            <h2 className="mt-1 text-2xl font-semibold text-base-900 dark:text-base-100">
              Métricas da infraestrutura AWS
            </h2>
            <p className="mt-1 text-sm text-base-600 dark:text-base-400">
              CPU, volume de requests e latência com atualização automática.
            </p>
          </div>

          <button
            className="rounded-lg border border-base-300 bg-white px-4 py-2 text-sm font-medium text-base-700 transition-colors hover:bg-base-200 disabled:cursor-not-allowed disabled:opacity-60 dark:border-base-700 dark:bg-base-900 dark:text-base-200 dark:hover:bg-base-800"
            type="button"
            onClick={refresh}
            disabled={loading || refreshing}
          >
            {refreshing ? "Atualizando..." : "Atualizar agora"}
          </button>
        </div>
      </header>

      {loading ? (
        <StatePanel
          title="Carregando métricas"
          description="Buscando os dados mais recentes da API para montar o dashboard."
        />
      ) : null}

      {!loading && error ? (
        <StatePanel
          title="Falha ao carregar métricas"
          description={error}
          actionLabel="Tentar novamente"
          onAction={refresh}
        />
      ) : null}

      {!loading && !error && isEmpty ? (
        <StatePanel
          title="Nenhum dado disponível"
          description="Ainda não há métricas para exibir. Execute a coleta no backend e tente novamente."
          actionLabel="Recarregar"
          onAction={refresh}
        />
      ) : null}

      {!loading && !error && !isEmpty && data ? (
        <>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {data.summary.map((metric) => (
              <MetricCard key={metric.key} metric={metric} />
            ))}
          </div>

          <section className="animate-fade-in-up rounded-xl border border-base-200 bg-white p-5 shadow-card transition-colors dark:border-base-700 dark:bg-base-900">
            <div className="mb-5">
              <h3 className="text-lg font-semibold text-base-900 dark:text-base-100">
                Série temporal das métricas
              </h3>
              <p className="mt-1 text-sm text-base-600 dark:text-base-400">
                Última atualização em {data.generatedAtLabel}. Janela padrão de 180 minutos.
              </p>
            </div>
            <MetricsChart data={data.timeline} />
          </section>
        </>
      ) : null}
    </section>
  );
}
