export default function Footer() {
  return (
    <footer className="border-t border-border bg-surface">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <div className="text-xs text-subtle">
          SuperDocs Engineering Assessment
        </div>
        <div className="text-xs text-subtle">
          Built with Python, FastAPI, React, PostgreSQL
        </div>
      </div>
    </footer>
  );
}
