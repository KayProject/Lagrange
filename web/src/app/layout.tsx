import type { Metadata, Viewport } from "next";
import { Archivo, Public_Sans, Source_Serif_4 } from "next/font/google";
import { ConsentBanner } from "../ui/ConsentBanner";
import "../ui/tokens.css";
import "../ui/base.css";

const sans = Public_Sans({ subsets: ["latin"], weight: ["400", "600"], variable: "--font-sans", display: "swap" });
const display = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--font-display", display: "swap" });
const serif = Source_Serif_4({ subsets: ["latin"], variable: "--font-serif", display: "swap" });

const description = "Read a UK law as it stood on any date, compare two dates side by side, and see every amendment since your team's last review, with the amending Act named.";
export const metadata: Metadata = {
  title: "Lagrange: what a UK law said on any date",
  description,
  applicationName: "Lagrange",
  icons: { icon: "/favicon.svg" },
  openGraph: { type: "website", siteName: "Lagrange", title: "Lagrange", description },
  twitter: { card: "summary_large_image", title: "Lagrange", description },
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
