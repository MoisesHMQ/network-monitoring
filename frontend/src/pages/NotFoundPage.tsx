import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <section className="rounded-xl border border-base-200 bg-white p-8 shadow-card transition-colors dark:border-base-700 dark:bg-base-900">
      <p className="text-sm font-semibold uppercase tracking-[0.2em] text-base-500 dark:text-base-400">404</p>
      <h2 className="mt-1 text-2xl font-semibold text-base-900 dark:text-base-100">Página não encontrada</h2>
      <p className="mt-2 text-sm text-base-600 dark:text-base-400">
        A rota informada não existe. Volte para o dashboard principal.
      </p>
      <Link
        className="mt-5 inline-flex rounded-lg bg-base-900 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-base-700 dark:bg-base-100 dark:text-base-900 dark:hover:bg-base-300"
        to="/dashboard"
      >
        Ir para Dashboard
      </Link>
    </section>
  );
}
