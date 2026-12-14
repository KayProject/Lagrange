import type { Metadata } from "next";
import { AppHeader } from "../ui/app/AppHeader";
import "../ui/app/app.css";
import "../ui/legal.css";

export const metadata: Metadata = { title: "Not found · Lagrange" };

export default function NotFound() {
  return (
    <div className="lg">
      <header className="lg-head"><AppHeader /></header>
      <main className="lg-main"><h1>There is nothing here</h1><p>The link may be wrong or out of date. <a href="/">Open Lagrange</a></p></main>
    </div>
  );
}
