import type { Metadata } from "next";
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
        <header className="border-b">
          <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4">
            <span className="text-lg font-semibold tracking-tight">
              AI-Interviewer
            </span>
            <nav className="flex items-center gap-4 text-sm text-muted-foreground">
              <span>Матеріали</span>
              <span>Тести</span>
              <span>AI-Чат</span>
              <span>Профіль</span>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>
      </body>
    </html>
  );
}
