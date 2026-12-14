export type LegalPage = "terms" | "privacy" | "cookies";

const UPDATED = "14 December 2026";

export function Legal({ page }: { page: LegalPage }) {
  return (
    <main className="content legal" id="main">
      {page === "terms" && <Terms />}
      {page === "privacy" && <Privacy />}
      {page === "cookies" && <Cookies />}
      <p className="muted">Last updated {UPDATED}. <a href="/">Back to Lagrange</a></p>
    </main>
  );
}

function Terms() {
  return (
    <>
      <h2>Terms of use</h2>
      <p>Lagrange is run by Namite Studio, a remote studio. By using it you agree to these terms.</p>
      <h3>What Lagrange is</h3>
      <p>Lagrange shows the wording of UK legislation as it stood on a date you choose, compares two dates, and keeps a record of your team's reviews. It covers the Parts of the five Acts in its catalogue, using the versions published on legislation.gov.uk.</p>
      <h3>Not legal advice</h3>
      <p>Lagrange is a research tool. Its output can be incomplete: a version can be missing from the record, an amendment note can be read wrongly, and the record can lag behind the official site. Check the linked source on legislation.gov.uk before you rely on any wording, and take legal advice for decisions that depend on it.</p>
      <h3>Source text</h3>
      <p>Statute text is Crown copyright and is used under the Open Government Licence v3.0. Lagrange's own code is released under the Apache License 2.0.</p>
      <h3>Your use</h3>
      <p>Do not use Lagrange to overload its servers or to get at other teams' records. Anything you enter, such as a team name, a review note or a sign-off name, must be yours to enter.</p>
      <h3>Liability</h3>
      <p>Lagrange is provided as it is, with no warranty. To the extent the law allows, Namite Studio is not liable for loss caused by relying on it.</p>
    </>
  );
}

function Privacy() {
  return (
    <>
      <h2>Privacy</h2>
      <p>Namite Studio, a remote studio, is responsible for the data described here.</p>
      <h3>What we keep</h3>
      <p>When you record a review or sign off a change, Lagrange stores the team name, the review date, your note and the sign-off name you typed, in its own database. These records exist so your team can see what changed since its last review. There are no accounts, and we do not ask for an email address.</p>
      <p>The server keeps short request logs, which include your IP address, to keep the service running and to investigate abuse.</p>
      <h3>Questions you ask</h3>
      <p>If you send a free-text question to the API, its text goes to NVIDIA's model service, or to Groq's if NVIDIA is unavailable, to write the answer. Nothing else you enter is sent to them.</p>
      <h3>What we do not do</h3>
      <p>No analytics, no advertising, no tracking pixels, and fonts are served from Lagrange's own server, so your browser makes no requests to third parties when you read a law.</p>
      <h3>Your rights</h3>
      <p>You can ask us to show, correct or delete the records your team has stored. If you are in the UK or the EU you can also complain to your data protection authority.</p>
    </>
  );
}

function Cookies() {
  return (
    <>
      <h2>Cookies and storage</h2>
      <p>Lagrange sets no cookies.</p>
      <p>It keeps two values in your browser's local storage: the team name you entered, so your reviews stay linked when you come back, and a note that you have seen the storage notice. Both stay on your device. Clear your browser's site data to remove them.</p>
    </>
  );
}
