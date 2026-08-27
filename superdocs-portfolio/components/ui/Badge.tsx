type BadgeProps = {
  variant?: "default" | "accent" | "success" | "warning" | "danger" | "pending";
  children: React.ReactNode;
};

const variants = {
  default: "bg-surface-soft text-muted border-border",
  accent: "bg-accent-soft text-accent-dark border-accent/20",
  success: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warning: "bg-amber-50 text-amber-700 border-amber-200",
  danger: "bg-red-50 text-red-700 border-red-200",
  pending: "bg-slate-50 text-slate-500 border-slate-200",
};

export default function Badge({ variant = "default", children }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${variants[variant]}`}
    >
      {children}
    </span>
  );
}
