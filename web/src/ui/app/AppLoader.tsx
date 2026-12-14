import { Mark } from "./Mark";

// The mark drawing itself while something loads.
export function AppLoader({ label }: { label?: string }) {
  return (
    <div className="ap-loader" role="status" aria-live="polite">
      <Mark />
      {label && <p className="ap-quiet">{label}</p>}
    </div>
  );
}
