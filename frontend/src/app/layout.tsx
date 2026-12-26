import type { Metadata } from "next";

import { AuthProvider } from "@/components/auth-provider";
import { MainContainer } from "@/components/main-container";
import { SiteHeader } from "@/components/site-header";

import "./globals.css";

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
    <html lang="uk">
      <body className="min-h-screen bg-background text-foreground">
        <AuthProvider>
          <SiteHeader />
          <MainContainer>{children}</MainContainer>
        </AuthProvider>
      </body>
    </html>
  );
}
