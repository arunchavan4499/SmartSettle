import { NavLink } from "react-router-dom";
import { Zap, PlayCircle, ShieldCheck, Layers, Activity } from "lucide-react";

const navItems = [
  { to: "/", icon: PlayCircle, label: "Schedule" },
  { to: "/verify", icon: ShieldCheck, label: "Verify" },
  { to: "/channels", icon: Layers, label: "Channels" },
];

export default function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <Zap size={22} />
        <span>SmartSettle</span>
      </div>

      <nav className="sidebar-nav">
        {navItems.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `sidebar-link ${isActive ? "active" : ""}`
            }
          >
            <Icon size={18} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-footer">
        <div className="health-badge">
          <Activity size={14} />
          <span>Backend: FastAPI</span>
        </div>
      </div>

      <style>{`
        .sidebar {
          position: fixed;
          top: 0;
          left: 0;
          width: 240px;
          height: 100vh;
          background: var(--bg-secondary);
          border-right: 1px solid var(--border);
          display: flex;
          flex-direction: column;
          z-index: 100;
        }

        .sidebar-brand {
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 24px 20px;
          font-size: 1.1rem;
          font-weight: 700;
          color: var(--text-primary);
          border-bottom: 1px solid var(--border);
        }

        .sidebar-brand svg {
          color: var(--accent);
        }

        .sidebar-nav {
          flex: 1;
          padding: 16px 12px;
          display: flex;
          flex-direction: column;
          gap: 4px;
        }

        .sidebar-link {
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 10px 14px;
          border-radius: var(--radius-sm);
          color: var(--text-secondary);
          font-size: 0.875rem;
          font-weight: 500;
          transition: all 0.15s;
          text-decoration: none;
        }

        .sidebar-link:hover {
          background: var(--bg-input);
          color: var(--text-primary);
        }

        .sidebar-link.active {
          background: var(--accent-glow);
          color: var(--accent);
        }

        .sidebar-footer {
          padding: 16px 20px;
          border-top: 1px solid var(--border);
        }

        .health-badge {
          display: flex;
          align-items: center;
          gap: 6px;
          font-size: 0.75rem;
          color: var(--text-muted);
        }

        @media (max-width: 768px) {
          .sidebar {
            display: none;
          }
        }
      `}</style>
    </aside>
  );
}
