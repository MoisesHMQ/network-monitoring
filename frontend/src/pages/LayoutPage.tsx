import { Outlet } from "react-router-dom";
import { Sidebar } from "../components/Sidebar";
import { useTheme } from "../hooks/useTheme";

export function LayoutPage() {
  const { isDark, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen transition-colors dark:bg-base-950 md:flex">
      <Sidebar isDark={isDark} onToggleTheme={toggleTheme} />
      <main className="flex-1 p-5 transition-colors md:p-8">
        <div className="mx-auto w-full max-w-7xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
