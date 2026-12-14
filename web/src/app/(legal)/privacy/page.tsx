import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy policy · Lagrange", alternates: { canonical: "/privacy" } };

export default function Page() {
  return (
    <>
      <h1>Privacy</h1>
      <p>Namite Studio, a remote studio, is responsible for the data described here.</p>
      <h2>What we keep</h2>
      <p>When you record a review or sign off a change, Lagrange stores the team name, the review date, your note, the sign-off name you typed and the laws your team watches, in its own database. These records exist so your team can see what changed since its last review. There are no accounts, and we do not ask for an email address.</p>
      <p>The server keeps short request logs, which include your IP address, to keep the service running and to investigate abuse.</p>
      <h2>Questions you ask</h2>
      <p>When you ask a question, its text goes to NVIDIA's model service, or to Groq's if NVIDIA is unavailable, to write the answer. Nothing else you enter is sent to them.</p>
      <h2>What we do not do</h2>
      <p>No analytics, no advertising, no tracking pixels, and fonts are served from Lagrange's own server, so your browser makes no requests to third parties when you read a law.</p>
      <h2>Your rights</h2>
      <p>You can ask us to show, correct or delete the records your team has stored. If you are in the UK or the EU you can also complain to your data protection authority.</p>
      <p className="updated">Last updated 14 December 2026.</p>
    </>
  );
}
