const STAGES = ["ingest", "extract", "analyze", "review", "complete"];

const STAGE_LABELS = {
  ingest: "Ingest",
  extract: "Extract",
  analyze: "Analyze",
  review: "Review",
  complete: "Complete",
};

export default function StageStepper({ currentStage, runStatus }) {
  const currentIndex = STAGES.indexOf(currentStage);
  const failed = runStatus === "failed";

  return (
    <div className="stage-stepper">
      {STAGES.map((stage, index) => {
        let state = "upcoming";

        if (failed && index === currentIndex) {
          state = "failed";
        } else if (index < currentIndex) {
          state = "done";
        } else if (index === currentIndex) {
          state = runStatus === "completed" ? "done" : "active";
        }

        return (
          <div key={stage} className={`stage-step ${state}`}>
            <span className="stage-marker" />

            <span className="stage-label">{STAGE_LABELS[stage]}</span>

            {index < STAGES.length - 1 && (
              <span className="stage-connector" />
            )}
          </div>
        );
      })}
    </div>
  );
}
