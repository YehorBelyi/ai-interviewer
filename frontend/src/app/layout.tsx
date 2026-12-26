import type { Metadata } from "next";
import { IBM_Plex_Mono, IBM_Plex_Sans } from "next/font/google";

import { AuthProvider } from "@/components/auth-provider";
import { MainContainer } from "@/components/main-container";
import { SiteHeader } from "@/components/site-header";

import "./globals.css";

const ibmPlexSans = IBM_Plex_Sans({
  subsets: ["latin", "cyrillic"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-sans",
  display: "swap",
});

const ibmPlexMono = IBM_Plex_Mono({
  subsets: ["latin", "cyrillic"],
  weight: ["400", "500"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "AI-Interviewer — ІТ-навчання та тестування з ШІ",
  description:
    "Платформа для вивчення ІТ-матеріалів, проходження тестів і RAG-менторства на базі Gemini API.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="uk" className={`${ibmPlexSans.variable} ${ibmPlexMono.variable}`}>
      <body className="min-h-screen bg-background font-sans text-foreground">
        <AuthProvider>
          <SiteHeader />
          <MainContainer>{children}</MainContainer>
        </AuthProvider>
      </body>
    </html>
  );
}
