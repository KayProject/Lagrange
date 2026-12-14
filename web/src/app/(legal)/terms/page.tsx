import type { Metadata } from "next";

export const metadata: Metadata = { title: "Terms of use · Lagrange", alternates: { canonical: "/terms" } };

export default function Page() {
  return (
    <>
      <h1>Terms of use</h1>
      <p>Lagrange is run by Namite Studio, a remote studio. By using it you agree to these terms.</p>
      <h2>What Lagrange is</h2>
      <p>Lagrange shows the wording of UK legislation as it stood on a date you choose, compares two dates, keeps a record of your team's reviews and watchlist, and answers dated questions with sources. It covers the Parts of the five Acts in its catalogue, using the versions published on legislation.gov.uk.</p>
      <h2>Not legal advice</h2>
      <p>Lagrange is a research tool. Its output can be incomplete: a version can be missing from the record, an amendment note can be read wrongly, and the record can lag behind the official site. Check the linked source on legislation.gov.uk before you rely on any wording, and take legal advice for decisions that depend on it.</p>
      <h2>Source text</h2>
      <p>Statute text is Crown copyright and is used under the Open Government Licence v3.0. Lagrange's own code is released under the Apache License 2.0.</p>
      <h2>Your use</h2>
      <p>Do not use Lagrange to overload its servers or to get at other teams' records. Anything you enter, such as a team name, a review note or a sign-off name, must be yours to enter.</p>
      <h2>Liability</h2>
      <p>Lagrange is provided as it is, with no warranty. To the extent the law allows, Namite Studio is not liable for loss caused by relying on it.</p>
      <p className="updated">Last updated 14 December 2026.</p>
    </>
  );
}
