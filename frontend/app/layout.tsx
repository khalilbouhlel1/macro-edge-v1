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
      <body className="mx-auto max-w-5xl bg-slate-950 px-4 py-4 leading-relaxed text-slate-100">
        <header className="mb-6 flex flex-wrap items-baseline gap-4 border-b border-slate-800 pb-2">
          <Link href="/" className="font-bold">
            MACRO EDGE AI
          </Link>
          <nav aria-label="Main" className="flex gap-4 text-sm text-slate-300">
            <Link href="/" className="hover:text-white">
              Dashboard
            </Link>
            <Link href="/news" className="hover:text-white">
              News
            </Link>
            <Link href="/calendar" className="hover:text-white">
              Calendar
            </Link>
            <Link href="/providers" className="hover:text-white">
              Providers
            </Link>
            <Link href="/evidence" className="hover:text-white">
              Evidence
            </Link>
          </nav>
        </header>
        {children}
      </body>
    </html>
  );
}
