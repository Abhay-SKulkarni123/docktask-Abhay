const STAGES = [
  { key: "ingest", label: "Ingest" },
  { key: "extract", label: "Extract" },
  { key: "analyze", label: "Analyze" },
  { key: "review", label: "Review" },
  { key: "complete", label: "Complete" },
];

type StageFlowProps = {
  currentStage?: string;
  showLabels?: boolean;
};

export default function StageFlow({
  currentStage = "complete",
  showLabels = true,
}: StageFlowProps) {
  const currentIndex = STAGES.findIndex((s) => s.key === currentStage);

  return (
    <div className="flex items-center gap-0">
      {STAGES.map((stage, index) => {
        const isDone = index < currentIndex;
        const isCurrent = index === currentIndex;

        return (
          <div key={stage.key} className="flex items-center">
            <div className="flex flex-col items-center gap-1.5">
              <div
                className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold transition-colors ${
                  isDone
                    ? "bg-success text-white"
                    : isCurrent
                      ? "bg-accent text-white"
                      : "bg-surface-soft text-subtle border border-border"
                }`}
              >
                {isDone ? (
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 14 14"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M3 7.5L5.5 10L11 4" />
                  </svg>
                ) : (
                  index + 1
                )}
              </div>
              {showLabels && (
                <span
                  className={`text-xs font-medium ${
                    isDone || isCurrent ? "text-ink" : "text-subtle"
                  }`}
                >
                  {stage.label}
                </span>
              )}
            </div>
            {index < STAGES.length - 1 && (
              <div
                className={`mx-1.5 h-px w-8 sm:w-12 ${
                  isDone ? "bg-success" : "bg-border"
                }`}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}
