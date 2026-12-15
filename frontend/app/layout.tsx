import type { Metadata } from "next";
import Link from "next/link";

import "./globals.css";

export const metadata: Metadata = {
  title: "MACRO EDGE AI",
  description: "Macro intelligence research aid for FX, metals and crypto.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="topbar">
          <Link href="/" className="brand">
            MACRO EDGE AI
          </Link>
          <nav aria-label="Main">
            <Link href="/">Dashboard</Link>
            <Link href="/news">News</Link>
            <Link href="/calendar">Calendar</Link>
            <Link href="/providers">Providers</Link>
            <Link href="/evidence">Evidence</Link>
          </nav>
        </header>
        {children}
      </body>
    </html>
  );
}
