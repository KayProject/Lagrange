// Lagrange's mark: an L on an emerald tile with an amber dot.
export function Mark({ className, title }: { className?: string; title?: string }) {
  return (
    <svg className={className} viewBox="0 0 64 64" role={title ? "img" : undefined} aria-label={title} aria-hidden={title ? undefined : true}>
      <rect className="mk-tile" width="64" height="64" rx="16" />
      <path className="mk-l" d="M20 14v30h24" />
      <circle className="mk-dot" cx="44" cy="20" r="5" />
    </svg>
  );
}
