import Badge from "@/components/ui/Badge";

type ProjectHeroProps = {
  eyebrow: string;
  title: string;
  description: string;
  badges: string[];
  links?: {
    label: string;
    href: string;
    pending?: boolean;
  }[];
};

export default function ProjectHero({
  eyebrow,
  title,
  description,
  badges,
  links = [],
}: ProjectHeroProps) {
  return (
    <div className="border-b border-border bg-surface py-16 sm:py-24">
      <div className="mx-auto max-w-5xl px-6">
        <div className="mb-4 text-xs font-semibold uppercase tracking-widest text-accent">
          {eyebrow}
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl lg:text-5xl">
          {title}
        </h1>
        <p className="mt-4 max-w-2xl text-lg leading-relaxed text-muted">
          {description}
        </p>

        <div className="mt-6 flex flex-wrap gap-2">
          {badges.map((badge) => (
            <Badge key={badge} variant="accent">
              {badge}
            </Badge>
          ))}
        </div>

        {links.length > 0 && (
          <div className="mt-8 flex flex-wrap gap-3">
            {links.map((link) =>
              link.pending ? (
                <span
                  key={link.label}
                  className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface-soft px-5 py-2.5 text-sm font-medium text-subtle"
                >
                  {link.label}
                  <span className="rounded-full bg-pending/10 px-2 py-0.5 text-xs text-pending">
                    Pending
                  </span>
                </span>
              ) : (
                <a
                  key={link.label}
                  href={link.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 rounded-lg bg-ink px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-ink/90"
                >
                  {link.label}
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 14 14"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M4 10L10 4M10 4H5M10 4V9" />
                  </svg>
                </a>
              )
            )}
          </div>
        )}
      </div>
    </div>
  );
}
