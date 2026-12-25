"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";

export function SiteHeader() {
  const { user, loading, logout } = useAuth();
  const router = useRouter();

  async function handleLogout() {
    await logout();
    router.push("/");
  }

  return (
    <header className="border-b">
      <div className="mx-auto flex h-14 max-w-5xl items-center justify-between gap-4 px-4">
        <div className="flex items-center gap-6">
          <Link href="/" className="text-lg font-semibold tracking-tight">
            AI-Interviewer
          </Link>
          <nav className="hidden items-center gap-4 text-sm text-muted-foreground sm:flex">
            <Link href="/" className="transition-colors hover:text-foreground">
              Головна
            </Link>
            {user && (
              <Link
                href="/profile"
                className="transition-colors hover:text-foreground"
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
              <Badge variant="secondary" className="uppercase">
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
