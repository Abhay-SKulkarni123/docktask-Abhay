import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import Navigation from "@/components/layout/Navigation";
import Footer from "@/components/layout/Footer";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "SuperDocs",
  description:
    "Agentic document intelligence platform built for the SuperDocs engineering assessment. Full-stack system with LLM integration, evidence grounding, and human-in-the-loop review.",
  icons: {
    icon: "/favicon.svg",
  },
  keywords: [
    "SuperDocs",
    "engineering assessment",
    "document intelligence",
    "agentic system",
    "FastAPI",
    "React",
    "LLM",
    "case study",
  ],
  openGraph: {
    type: "website",
    locale: "en_US",
    siteName: "SuperDocs",
    title: "SuperDocs",
    description:
      "Agentic document intelligence platform built for the SuperDocs engineering assessment.",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${inter.variable} h-full`}>
      <body className="min-h-full flex flex-col font-sans antialiased">
        <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
          <div className="orb orb--1" />
          <div className="orb orb--2" />
          <div className="orb orb--3" />
        </div>
        <div className="relative z-10 flex min-h-full flex-col">
          <Navigation />
          <main className="flex-1">{children}</main>
          <Footer />
        </div>
      </body>
    </html>
  );
}
