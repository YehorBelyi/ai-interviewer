"use client";

import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { fetchHealth, type HealthStatus } from "@/lib/api";

export function HealthBadge() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch(() => {
        if (active) setError(true);
      });
    return () => {
      active = false;
    };
  }, []);

  if (error) {
    return (
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Badge variant="destructive">API Offline</Badge>
        <span className="text-muted-foreground">
          Запусти FastAPI на http://localhost:8000
        </span>
      </div>
    );
  }

  if (!health) {
    return <Badge variant="secondary">Перевірка сервісів...</Badge>;
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Badge variant={health.status === "ok" ? "default" : "destructive"}>
        API: {health.status}
      </Badge>
      <Badge variant="outline">PostgreSQL: {health.postgres}</Badge>
      <Badge variant="outline">pgvector: {health.pgvector}</Badge>
      <Badge variant="outline">Redis: {health.redis}</Badge>
    </div>
  );
}
