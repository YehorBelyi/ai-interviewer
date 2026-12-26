"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Calendar, Clock, Sparkles } from "lucide-react";

import { MarkdownContent } from "@/components/markdown-content";
import { Badge, levelBadgeVariant } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { type MaterialDetail, fetchMaterialById } from "@/lib/api";

export default function MaterialDetailPage() {
  const params = useParams<{ id: string }>();
  const rawId = Array.isArray(params?.id) ? params.id[0] : params?.id;
  const materialId = rawId ? Number(rawId) : Number.NaN;

  const [material, setMaterial] = useState<MaterialDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!Number.isInteger(materialId) || materialId <= 0) {
      setError("Матеріал не знайдено");
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    fetchMaterialById(materialId)
      .then((data) => {
        if (!cancelled) {
          setMaterial(data);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Не вдалося завантажити матеріал."
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [materialId]);

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="h-4 w-44 animate-pulse rounded bg-muted" />
        <Card className="animate-pulse">
          <CardContent className="space-y-4 p-6 sm:p-8">
            <div className="flex gap-2">
              <div className="h-5 w-16 rounded bg-muted" />
              <div className="h-5 w-16 rounded bg-muted" />
            </div>
            <div className="h-8 w-4/5 rounded bg-muted" />
            <div className="h-4 w-full rounded bg-muted" />
            <div className="h-4 w-full rounded bg-muted" />
            <div className="h-4 w-3/4 rounded bg-muted" />
          </CardContent>
        </Card>
      </div>
    );
  }

  if (error || !material) {
    return (
      <div className="mx-auto max-w-xl">
        <Card>
          <CardContent className="space-y-4 p-6 text-center">
            <h1 className="text-xl font-semibold">
              {error ?? "Матеріал не знайдено"}
            </h1>
            <p className="text-sm text-muted-foreground">
              Перевірте посилання або поверніться до каталогу навчальних
              матеріалів.
            </p>
            <Link href="/materials" className={buttonVariants({ size: "sm" })}>
              До каталогу матеріалів
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <article className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/materials"
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          До каталогу матеріалів
        </Link>

        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1 tabular-nums">
            <Clock className="h-3.5 w-3.5" />~{material.reading_time_minutes} хв
            читання
          </span>
          <span className="inline-flex items-center gap-1 tabular-nums">
            <Calendar className="h-3.5 w-3.5" />
            {new Date(material.created_at).toLocaleDateString("uk-UA")}
          </span>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Link href={`/materials?category=${material.category_slug}`}>
          <Badge variant="secondary">{material.category_name}</Badge>
        </Link>
        <Link href={`/materials?level=${material.level}`}>
          <Badge
            variant={levelBadgeVariant(material.level)}
            className="uppercase"
          >
            {material.level}
          </Badge>
        </Link>
        {material.is_ai_generated && (
          <Badge variant="default" className="gap-1">
            <Sparkles className="h-3 w-3" />
            AI
          </Badge>
        )}
      </div>

      <Card>
        <CardContent className="p-6 sm:p-10">
          <MarkdownContent content={material.content_md} />
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
        <Link
          href={`/tests?category=${material.category_slug}&level=${material.level}`}
          className={buttonVariants({ size: "sm" })}
        >
          Перевірити знання з теми
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={`/materials?category=${material.category_slug}`}
            className={buttonVariants({ variant: "outline", size: "sm" })}
          >
            Інші матеріали з {material.category_name}
          </Link>
          <Link
            href="/materials"
            className={buttonVariants({ variant: "ghost", size: "sm" })}
          >
            Усі матеріали
          </Link>
        </div>
      </div>
    </article>
  );
}
