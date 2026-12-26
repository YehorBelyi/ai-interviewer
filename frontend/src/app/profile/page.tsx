"use client";

import { useRouter } from "next/navigation";

import { AuthGuard } from "@/components/auth-guard";
import { useAuth } from "@/components/auth-provider";
import { Badge, levelBadgeVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

function ProfileContent() {
  const { user, logout } = useAuth();
  const router = useRouter();

  if (!user) {
    return null;
  }

  async function handleLogout() {
    await logout();
    router.push("/login");
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-2">
            <div>
              <CardTitle className="text-xl">{user.full_name}</CardTitle>
              <CardDescription>{user.email}</CardDescription>
            </div>
            <Badge
              variant={levelBadgeVariant(user.target_level)}
              className="uppercase"
            >
              {user.target_level}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-2 text-sm sm:grid-cols-2">
            <div>
              <span className="text-muted-foreground">Цільовий рівень: </span>
              <span className="font-medium uppercase">{user.target_level}</span>
            </div>
            <div>
              <span className="text-muted-foreground">Дата реєстрації: </span>
              <span className="font-medium">
                {new Date(user.created_at).toLocaleDateString("uk-UA")}
              </span>
            </div>
          </div>

          <Button variant="outline" onClick={handleLogout}>
            Вийти з акаунту
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Історія тестування</CardTitle>
          <CardDescription>
            Ви ще не проходили тестів. Після завершення першого тесту тут
            з&apos;являться ваші результати, відповіді та пояснення до питань.
          </CardDescription>
        </CardHeader>
      </Card>
    </div>
  );
}

export default function ProfilePage() {
  return (
    <AuthGuard>
      <ProfileContent />
    </AuthGuard>
  );
}
