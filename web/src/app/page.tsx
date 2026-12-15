import type { Metadata } from "next";
import { Workspace } from "../ui/app/Workspace";
import "../ui/kit/pill-button.css";
import "../ui/kit/select-menu.css";
import "../ui/app/app.css";
import "../ui/views/views.css";

export const metadata: Metadata = { alternates: { canonical: "/" } };

export default function Home() {
  return <div className="ap"><Workspace /></div>;
}
