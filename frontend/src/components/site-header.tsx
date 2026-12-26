"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { useAuth } from "@/components/auth-provider";
import { Badge, levelBadgeVariant } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";

export function SiteHeader() {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  async function handleLogout() {
    await logout();
    router.push("/");
  }

  function navLinkClass(href: string, activePrefix = href) {
    const isActive =
      href === "/"
        ? pathname === "/"
        : pathname === activePrefix || pathname.startsWith(`${activePrefix}/`);
    return isActive
      ? "font-medium text-foreground transition-colors"
      : "text-muted-foreground transition-colors hover:text-foreground";
  }

  return (
    <header className="border-b">
      <div className="mx-auto flex h-14 max-w-5xl items-center justify-between gap-4 px-4">
        <div className="flex items-center gap-4 sm:gap-6">
          <Link href="/" className="text-lg font-semibold tracking-tight">
            AI-Interviewer
          </Link>
          <nav className="flex items-center gap-4 text-sm">
            <Link href="/" className={`hidden sm:inline ${navLinkClass("/")}`}>
              Головна
            </Link>
            <Link href="/materials" className={navLinkClass("/materials")}>
              Матеріали
            </Link>
            <Link href="/tests" className={navLinkClass("/tests")}>
              Тести
            </Link>
            <Link href="/chat" className={navLinkClass("/chat")}>
              AI-ментор
            </Link>
            {user && (
              <Link
                href="/profile"
                className={`hidden md:inline ${navLinkClass("/profile")}`}
              >
                Особистий кабінет
              </Link>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-2">
          {loading ? (
            <span className="text-xs text-muted-foreground">...</span>
          ) : user ? (
            <>
              <Link
                href="/profile"
                className="text-sm font-medium hover:underline"
              >
                {user.full_name}
              </Link>
              <Badge
                variant={levelBadgeVariant(user.target_level)}
                className="uppercase"
              >
                {user.target_level}
              </Badge>
              <Button variant="outline" size="sm" onClick={handleLogout}>
                Вийти
              </Button>
            </>
          ) : (
            <>
              <Link
                href="/login"
                className={buttonVariants({ variant: "ghost", size: "sm" })}
              >
                Увійти
              </Link>
              <Link
                href="/register"
                className={buttonVariants({ size: "sm" })}
              >
                Реєстрація
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
