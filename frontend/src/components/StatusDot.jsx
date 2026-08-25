export default function StatusDot({ status = "checking" }) {
  return <span className={`status-dot ${status}`} aria-hidden="true" />;
}
