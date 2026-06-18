import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { Activity, BarChart2, GitCompare, List, Settings } from "lucide-react";
import Dashboard from "./components/Dashboard";
import TraceList from "./components/TraceList";
import TraceDetail from "./components/TraceDetail";
import ClustersPage from "./components/ClustersPage";

const NAV = [
  { to: "/", icon: BarChart2, label: "Dashboard" },
  { to: "/traces", icon: List, label: "Traces" },
  { to: "/clusters", icon: Activity, label: "Clusters" },
];

export default function App() {
  return (
    <BrowserRouter>
      <div className="flex h-screen overflow-hidden">
        {/* Sidebar */}
        <nav className="w-56 bg-gray-900 border-r border-gray-800 flex flex-col py-6 px-3 gap-1 shrink-0">
          <div className="px-3 mb-6">
            <span className="text-lg font-bold text-indigo-400">AgentOps</span>
            <p className="text-xs text-gray-500 mt-0.5">Agent Observability</p>
          </div>
          {NAV.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? "bg-indigo-900/60 text-indigo-300"
                    : "text-gray-400 hover:bg-gray-800 hover:text-gray-200"
                }`
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Main */}
        <main className="flex-1 overflow-auto">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/traces" element={<TraceList />} />
            <Route path="/traces/:traceId" element={<TraceDetail />} />
            <Route path="/clusters" element={<ClustersPage />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}
