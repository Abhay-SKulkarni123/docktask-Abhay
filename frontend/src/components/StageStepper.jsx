const STAGE_ORDER = [
  "ingest",
  "extract",
  "analyze",
  "review",
  "complete",
];

const STAGE_LABELS = {
  ingest: "Ingest",
  extract: "Extract",
  analyze: "Analyze",
  review: "Review",
  complete: "Complete",
};

export default function StageStepper({ currentStage, runStatus }) {
  if (!currentStage) return null;

  const idx = STAGE_ORDER.indexOf(currentStage);
  const isFailed = runStatus === "failed";
  // When the pipeline reaches its final "complete" stage, every stage —
  // including Complete itself — is done.
  const pipelineComplete =
    !isFailed && currentStage === "complete";

  return (
    <div className="stage-track">
      {STAGE_ORDER.map((s, i) => {
        const isDone = !isFailed && (pipelineComplete || idx > i);
        const isCurrent = s === currentStage;

        const cls = [
          "stage",
          isDone ? "done" : "",
          isCurrent ? "active" : "",
        ]
          .filter(Boolean)
          .join(" ");

        return (
          <span key={s} className="stage-track-item" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className={cls}>
              <span className="stage-marker">{isDone ? "✓" : ""}</span>
              <span>{STAGE_LABELS[s] || s}</span>
            </span>
            {i < STAGE_ORDER.length - 1 && (
              <span className={`stage-connector ${isDone ? "done" : ""}`} />
            )}
          </span>
        );
      })}
    </div>
  );
}
