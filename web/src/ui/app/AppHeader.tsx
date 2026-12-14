import { Mark } from "./Mark";

// The mark and name, top of the rail.
export function AppHeader() {
  return (
    <div className="ap-bar">
      <a className="ap-brand" href="/" aria-label="Lagrange home">
        <Mark />
        <span>Lagrange</span>
      </a>
    </div>
  );
}
