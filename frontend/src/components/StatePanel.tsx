type StatePanelProps = {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
};

export function StatePanel({ title, description, actionLabel, onAction }: StatePanelProps) {
  return (
    <section className="rounded-xl border border-base-300 bg-white p-8 text-center shadow-card transition-colors dark:border-base-700 dark:bg-base-900">
      <h2 className="text-xl font-semibold text-base-900 dark:text-base-100">{title}</h2>
      <p className="mx-auto mt-2 max-w-lg text-sm text-base-600 dark:text-base-400">{description}</p>
      {actionLabel && onAction ? (
        <button
          className="mt-5 rounded-lg bg-base-900 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-base-700 dark:bg-base-100 dark:text-base-900 dark:hover:bg-base-300"
          type="button"
          onClick={onAction}
        >
          {actionLabel}
        </button>
      ) : null}
    </section>
  );
}
