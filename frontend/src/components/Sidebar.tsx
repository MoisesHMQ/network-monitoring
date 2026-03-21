import { NavLink } from "react-router-dom";

const navItems = [
  { label: "Dashboard", path: "/dashboard" },
  { label: "Alertas", path: "/alerts" },
  { label: "Logs", path: "/logs" },
];

function getNavClass(isActive: boolean): string {
  const baseClass =
    "block rounded-lg px-3 py-2 text-sm font-medium transition-colors duration-200";
  if (isActive) {
    return `${baseClass} bg-base-800 text-white dark:bg-base-100 dark:text-base-900`;
  }

  return `${baseClass} text-base-700 hover:bg-base-200 dark:text-base-300 dark:hover:bg-base-800`;
}

type SidebarProps = {
  isDark: boolean;
  onToggleTheme: () => void;
};

export function Sidebar({ isDark, onToggleTheme }: SidebarProps) {
  return (
    <aside className="w-full border-b border-base-300 bg-white/95 p-4 backdrop-blur-md transition-colors dark:border-base-700 dark:bg-base-900/95 md:h-screen md:w-64 md:border-b-0 md:border-r md:p-6">
      <div className="mb-6 flex items-center justify-between md:block">
        <div>
          <span className="text-xs font-semibold uppercase tracking-[0.2em] text-base-600 dark:text-base-400">
            AWS Monitor
          </span>
          <h1 className="mt-1 text-lg font-semibold text-base-900 dark:text-base-100">
            Infra Observability
          </h1>
        </div>
      </div>

      <nav className="grid gap-2">
        {navItems.map((item) => (
          <NavLink key={item.path} to={item.path} className={({ isActive }) => getNavClass(isActive)}>
            {item.label}
          </NavLink>
        ))}
      </nav>

      <button
        type="button"
        onClick={onToggleTheme}
        className="mt-6 w-full rounded-lg border border-base-300 px-3 py-2 text-sm font-medium text-base-700 transition-colors hover:bg-base-200 dark:border-base-700 dark:text-base-200 dark:hover:bg-base-800"
      >
        {isDark ? "Modo claro" : "Modo escuro"}
      </button>
    </aside>
  );
}
