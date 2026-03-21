import { AlertItem } from "../components/AlertItem";
import { StatePanel } from "../components/StatePanel";
import { useAlerts } from "../hooks/useAlerts";

export function AlertsPage() {
  const { alerts, loading, error, isEmpty, refresh } = useAlerts();

  if (loading) {
    return (
      <StatePanel
        title="Carregando alertas"
        description="Buscando alertas mais recentes na API."
      />
    );
  }

  if (error) {
    return (
      <StatePanel
        title="Falha ao carregar alertas"
        description={error}
        actionLabel="Tentar novamente"
        onAction={refresh}
      />
    );
  }

  if (isEmpty) {
    return (
      <StatePanel
        title="Nenhum alerta disponível"
        description="A API não retornou alertas para o período atual."
        actionLabel="Atualizar"
        onAction={refresh}
      />
    );
  }

  return (
    <section className="space-y-5">
      <header className="rounded-xl border border-base-200 bg-white px-5 py-4 shadow-card transition-colors dark:border-base-700 dark:bg-base-900">
        <div className="flex items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-base-500 dark:text-base-400">
              Alertas
            </p>
            <h2 className="mt-1 text-2xl font-semibold text-base-900 dark:text-base-100">
              Eventos da infraestrutura
            </h2>
          </div>

          <button
            className="rounded-lg border border-base-300 px-4 py-2 text-sm font-medium text-base-700 transition-colors hover:bg-base-100 dark:border-base-700 dark:text-base-200 dark:hover:bg-base-800"
            type="button"
            onClick={refresh}
          >
            Atualizar
          </button>
        </div>
      </header>

      <div className="grid gap-4">
        {alerts.map((alert) => (
          <AlertItem key={alert.id} alert={alert} />
        ))}
      </div>
    </section>
  );
}
