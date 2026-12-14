import { CookieIcon, ScrollIcon, ShieldCheckIcon } from "@phosphor-icons/react/dist/ssr";
import { AppHeader } from "../../ui/app/AppHeader";
import "../../ui/app/app.css";
import "../../ui/legal.css";

const LINKS = [
  { href: "/terms", label: "Terms of use", Icon: ScrollIcon },
  { href: "/privacy", label: "Privacy policy", Icon: ShieldCheckIcon },
  { href: "/cookies", label: "Cookie policy", Icon: CookieIcon },
];

export default function LegalLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="lg">
      <header className="lg-head"><AppHeader /></header>
      <main className="lg-main">{children}</main>
      <footer className="lg-foot">
        <nav aria-label="Legal">
          {LINKS.map(({ href, label, Icon }) => (
            <a key={href} href={href} aria-label={label} title={label} className="hm-foot-icon"><Icon weight="fill" size={20} aria-hidden="true" /></a>
          ))}
        </nav>
        <p>Lagrange is made by Namite Studio. © {new Date().getFullYear()} NAMITE STUDIOS</p>
      </footer>
    </div>
  );
}
