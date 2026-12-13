import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MACRO EDGE AI",
  description: "Macro intelligence research aid for FX, metals and crypto.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
