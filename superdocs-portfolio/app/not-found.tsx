import Link from "next/link";
import Section from "@/components/ui/Section";

export default function NotFound() {
  return (
    <Section>
      <div className="flex min-h-[50vh] flex-col items-center justify-center text-center">
        <div className="text-6xl font-bold text-border">404</div>
        <h1 className="mt-4 text-xl font-bold text-ink">Page not found</h1>
        <p className="mt-2 max-w-md text-sm text-muted">
          The page you are looking for does not exist or has been moved.
        </p>
        <Link
          href="/"
          className="mt-6 inline-flex items-center gap-2 rounded-lg bg-ink px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-ink/90"
        >
          Back to home
        </Link>
      </div>
    </Section>
  );
}
