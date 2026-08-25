import { useState } from "react";
import "./App.css";
import Overview from "./views/Overview.jsx";
import Documents from "./views/Documents.jsx";
import Runs from "./views/Runs.jsx";
import RunDetail from "./views/RunDetail.jsx";

const NAV_ITEMS = [
  { key: "overview", icon: "âŒ‚", label: "Overview" },
  { key: "documents", icon: "â–¤", label: "Documents" },
  { key: "runs", icon: "â—·", label: "Runs" },
];

function StatusDot({ status }) {
  return <span className={`status-dot ${status}`} aria-hidden="true" />;
}

function Sidebar({ activeView, onNavigate }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">S</div>

        <div>
          <div className="brand-name">SuperDocs</div>
          <div className="brand-subtitle">Document intelligence</div>
        </div>
      </div>

      <nav className="navigation" aria-label="Main navigation">
        <div className="nav-section-label">Workspace</div>

        {NAV_ITEMS.map((item) => (
          <button
            key={item.key}
            className={`nav-item ${activeView === item.key ? "active" : ""}`}
            type="button"
            onClick={() => onNavigate(item.key)}
          >
            <span className="nav-icon">{item.icon}</span>
            <span>{item.label}</span>
          </button>
        ))}

        <div className="nav-section-label nav-section-spaced">Manage</div>

        <button
          className={`nav-item ${activeView === "settings" ? "active" : ""}`}
          type="button"
          onClick={() => onNavigate("settings")}
        >
          <span className="nav-icon">âš™</span>
          <span>Settings</span>
        </button>
      </nav>

      <div className="sidebar-footer">
        <div className="connection-card">
          <div className="connection-header">
            <span>System</span>
            <StatusDot status="checking" />
          </div>
          <span className="connection-text">Checking connection</span>
        </div>

        <div className="profile">
          <div className="avatar">A</div>
          <div className="profile-copy">
            <strong>Workspace</strong>
            <span>SuperDocs</span>
          </div>
          <span className="profile-menu">â€¢â€¢â€¢</span>
        </div>
      </div>
    </aside>
  );
}
function Header({ onUpload }) {
  return (
    <header className="topbar">
      <div className="mobile-brand">
        <div className="brand-mark small">S</div>
        <span>SuperDocs</span>
      </div>

      <div className="topbar-actions">
        <button className="icon-button" type="button" aria-label="Notifications">
          ♢
        </button>

        <button className="primary-button" type="button" onClick={onUpload}>
          <span>+</span>
          Upload document
        </button>
      </div>
    </header>
  );
}

export default function App() {
  const [view, setView] = useState({ name: "overview" });

  const navigate = (key) => setView({ name: key });

  const openRun = (runId) => {
    setView({ name: "runDetail", runId });
    window.scrollTo(0, 0);
  };

  const startUpload = () => setView({ name: "documents" });

  return (
    <div className="app-shell">
      <Sidebar activeView={view.name} onNavigate={navigate} />

      <div className="main-area">
        <Header onUpload={startUpload} />

        <main className="workspace">
          {view.name === "overview" && (
            <Overview onOpenRun={openRun} onStartUpload={startUpload} />
          )}

          {view.name === "documents" && <Documents onOpenRun={openRun} />}

          {view.name === "runs" && <Runs onOpenRun={openRun} />}

          {view.name === "runDetail" && (
            <RunDetail runId={view.runId} onBack={() => navigate("runs")} />
          )}

          {view.name === "settings" && (
            <section className="section-heading">
              <div>
                <h2>Settings</h2>

                <p>
                  Backend API: <code>http://127.0.0.1:8000</code> · LLM mode:
                  deterministic fallback unless OPENAI_API_KEY is configured.
                </p>
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}

