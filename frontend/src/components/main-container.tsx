"use client";

import { usePathname } from "next/navigation";

export function MainContainer({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isChatRoute = pathname === "/chat" || pathname.startsWith("/chat/");

  if (isChatRoute) {
    return (
      <main className="h-[calc(100dvh-3.5rem)] w-full overflow-hidden">
        {children}
      </main>
    );
  }

  return <main className="mx-auto max-w-5xl px-4 py-8">{children}</main>;
}
