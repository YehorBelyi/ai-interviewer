"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { registerUser, type TargetLevel } from "@/lib/api";

const LEVELS: { value: TargetLevel; label: string }[] = [
  { value: "junior", label: "Junior" },
  { value: "middle", label: "Middle" },
  { value: "senior", label: "Senior" },
];

export default function RegisterPage() {
  const router = useRouter();
  const { setUser } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [targetLevel, setTargetLevel] = useState<TargetLevel>("junior");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await registerUser({
        full_name: fullName,
        email,
        password,
        target_level: targetLevel,
      });
      setUser(user);
      router.push("/profile");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не вдалося зареєструватися"
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-md py-8">
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Реєстрація студента</CardTitle>
          <CardDescription>
            Створіть профіль, щоб зберігати прогрес, тести та пояснення від ШІ.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="fullName">Ім&apos;я</Label>
              <Input
                id="fullName"
                type="text"
                autoComplete="name"
                required
                minLength={2}
                placeholder="Олександр Коваленко"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                required
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="password">Пароль (мінімум 8 символів)</Label>
              <Input
                id="password"
                type="password"
                autoComplete="new-password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <Label>Цільовий рівень</Label>
              <div className="grid grid-cols-3 gap-2">
                {LEVELS.map((level) => (
                  <Button
                    key={level.value}
                    type="button"
                    variant={
                      targetLevel === level.value ? "default" : "outline"
                    }
                    size="sm"
                    onClick={() => setTargetLevel(level.value)}
                  >
                    {level.label}
                  </Button>
                ))}
              </div>
            </div>

            {error && (
              <p className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {error}
              </p>
            )}

            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Створення..." : "Зареєструватися"}
            </Button>
          </form>

          <p className="mt-4 text-center text-sm text-muted-foreground">
            Вже маєте акаунт?{" "}
            <Link
              href="/login"
              className="font-medium text-foreground underline underline-offset-4"
            >
              Увійти
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
