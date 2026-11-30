import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CampusHire AI — Autonomous Internship & Job Discovery",
  description:
    "AI-powered opportunity discovery, verification, and career intelligence platform initially built for PDPM IIITDM Jabalpur.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased dark:bg-slate-950 dark:text-slate-100">
        {children}
      </body>
    </html>
  );
}
