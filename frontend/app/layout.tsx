import type { Metadata } from "next";
import { Public_Sans, Source_Serif_4 } from "next/font/google";
import "./globals.css";

const sans = Public_Sans({ subsets: ["latin"], variable: "--font-sans" });
const serif = Source_Serif_4({ subsets: ["latin"], variable: "--font-serif" });

export const metadata: Metadata = {
  title: "SheriaAI Tanzania",
  description: "Taarifa za sheria za Tanzania kwa lugha rahisi, zenye vyanzo / Tanzanian legal information with sources",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="sw" className={`${sans.variable} ${serif.variable}`}>
      <body className="bg-chalk text-ink font-sans antialiased">{children}</body>
    </html>
  );
}
