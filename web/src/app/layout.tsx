import type { Metadata, Viewport } from "next";
import { Archivo, Public_Sans, Source_Serif_4 } from "next/font/google";
import { ConsentBanner } from "../ui/ConsentBanner";
import "../ui/tokens.css";
import "../ui/base.css";

const sans = Public_Sans({ subsets: ["latin"], weight: ["400", "600"], variable: "--font-sans", display: "swap" });
const display = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--font-display", display: "swap" });
const serif = Source_Serif_4({ subsets: ["latin"], variable: "--font-serif", display: "swap" });

const description = "Read a UK law as it stood on any date, compare two dates side by side, and see every amendment since your team's last review, with the amending Act named.";
const shareAlt = "Lagrange: section 194(3)(a) of the Equality Act 2010 with Charities Act 2006 struck through and Charities Act 2011 inserted, changed 14 March 2012.";
export const metadata: Metadata = {
  metadataBase: new URL("https://lagrange.namite.xyz"),
  title: "Lagrange: what a UK law said on any date",
  description,
  applicationName: "Lagrange",
  icons: { icon: [{ url: "/favicon.ico", sizes: "48x48" }, { url: "/favicon.svg", type: "image/svg+xml" }], apple: "/apple-icon.png" },
  openGraph: { type: "website", siteName: "Lagrange", title: "Lagrange", description, images: [{ url: "/og.png", width: 1200, height: 630, alt: shareAlt }] },
  twitter: { card: "summary_large_image", title: "Lagrange", description, images: [{ url: "/og.png", alt: shareAlt }] },
};

export const viewport: Viewport = {
  width: "device-width", initialScale: 1, viewportFit: "cover",
  themeColor: [{ media: "(prefers-color-scheme: light)", color: "#eef4f1" }, { media: "(prefers-color-scheme: dark)", color: "#091510" }],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${display.variable} ${serif.variable}`}>
      <body>
        {children}
        <ConsentBanner />
      </body>
    </html>
  );
}
