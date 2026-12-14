import type { Metadata } from "next";

export const metadata: Metadata = { title: "Cookie policy · Lagrange", alternates: { canonical: "/cookies" } };

export default function Page() {
  return (
    <>
      <h1>Cookies and storage</h1>
      <p>Lagrange sets no cookies.</p>
      <p>It keeps two values in your browser's local storage: the team name you entered, so your reviews stay linked when you come back, and a note that you have seen the storage notice. Both stay on your device. Clear your browser's site data to remove them.</p>
      <p className="updated">Last updated 14 December 2026.</p>
    </>
  );
}
