import { useState } from "react";
import "./App.css";
import Overview from "./views/Overview.jsx";
import Documents from "./views/Documents.jsx";
import Runs from "./views/Runs.jsx";
import RunDetail from "./views/RunDetail.jsx";

export default function App() {
  const [view, setView] = useState({ name: "overview" });

  const navigate = (key) => {
    setView({ name: key });
    window.scrollTo(0, 0);
  };

  const openRun = (runId) => {
    setView({ name: "runDetail", runId });
    window.scrollTo(0, 0);
  };

  const startAnalysis = () => navigate("documents");

  const activeNav = view.name === "runDetail" ? "runs" : view.name;

  return (
    <div className="app-shell">
      <Header
        active={activeNav}
        onNavigate={navigate}
        onStartAnalysis={startAnalysis}
      />

      <main className="main-area">
        <div className="page">
          {view.name === "overview" && (
            <Overview
              onOpenRun={openRun}
              onStartAnalysis={startAnalysis}
              onViewAll={() => navigate("runs")}
            />
          )}

          {view.name === "documents" && (
            <Documents onOpenRun={openRun} />
          )}

          {view.name === "runs" && (
            <Runs onOpenRun={openRun} onStartAnalysis={startAnalysis} />
          )}

          {view.name === "runDetail" && (
            <RunDetail runId={view.runId} onBack={() => navigate("runs")} />
          )}
        </div>
      </main>
    </div>
  );
}

function Header({ active, onNavigate, onStartAnalysis }) {
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <button
          type="button"
          className="brand brand-button"
          aria-label="SuperDocs — go to Overview"
          title="SuperDocs — Overview"
          onClick={() => onNavigate("overview")}
        >
          <div className="brand-mark">S</div>
          <span className="brand-name">SuperDocs</span>
        </button>

        <nav className="nav nav-hide-mobile" aria-label="Main navigation">
          <button
            className={`nav-link ${active === "overview" ? "active" : ""}`}
            onClick={() => onNavigate("overview")}
          >
            Overview
          </button>
          <button
            className={`nav-link ${active === "runs" ? "active" : ""}`}
            onClick={() => onNavigate("runs")}
          >
            Analyses
          </button>
        </nav>

        <div className="topbar-actions">
          <button className="btn btn-primary" onClick={onStartAnalysis}>
            New analysis
          </button>
        </div>
      </div>
    </header>
  );
}
