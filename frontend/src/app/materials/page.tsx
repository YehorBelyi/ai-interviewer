"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { BookOpen, Clock, Search, Sparkles } from "lucide-react";

import { useAuth } from "@/components/auth-provider";
import { Badge, levelBadgeVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  type Category,
  type MaterialSummary,
  type TargetLevel,
  fetchCategories,
  fetchMaterials,
} from "@/lib/api";

const LEVELS: { value: TargetLevel; label: string }[] = [
  { value: "junior", label: "Junior" },
  { value: "middle", label: "Middle" },
  { value: "senior", label: "Senior" },
];

function parseLevel(raw: string | null): TargetLevel | undefined {
  if (raw === "junior" || raw === "middle" || raw === "senior") {
    return raw;
  }
  return undefined;
}

function MaterialsCatalogContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user } = useAuth();

  const activeCategory =
    searchParams.get("category")?.trim().toLowerCase() || undefined;
  const activeLevel = parseLevel(searchParams.get("level"));

  const [categories, setCategories] = useState<Category[]>([]);
  const [materials, setMaterials] = useState<MaterialSummary[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [categoriesData, materialsData] = await Promise.all([
        fetchCategories(),
        fetchMaterials({ category: activeCategory, level: activeLevel }),
      ]);
      setCategories(categoriesData);
      setMaterials(materialsData);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Не вдалося завантажити каталог матеріалів."
      );
    } finally {
      setLoading(false);
    }
  }, [activeCategory, activeLevel]);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  function updateFilters(next: { category?: string; level?: TargetLevel }) {
    const params = new URLSearchParams();
    if (next.category) {
      params.set("category", next.category);
    }
    if (next.level) {
      params.set("level", next.level);
    }
    const query = params.toString();
    router.replace(query ? `/materials?${query}` : "/materials", {
      scroll: false,
    });
  }

  const filteredMaterials = useMemo(() => {
    const normalized = searchQuery.trim().toLowerCase();
    if (!normalized) {
      return materials;
    }
    return materials.filter(
      (item) =>
        item.title.toLowerCase().includes(normalized) ||
        item.summary.toLowerCase().includes(normalized) ||
        item.category_name.toLowerCase().includes(normalized)
    );
  }, [materials, searchQuery]);

  const hasActiveFilters = Boolean(
    activeCategory || activeLevel || searchQuery.trim()
  );

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h1 className="text-3xl font-bold tracking-tight">
          Навчальні матеріали
        </h1>
        <p className="max-w-2xl text-muted-foreground">
          Структуровані конспекти з практичними прикладами коду та питаннями для
          підготовки до технічних співбесід за рівнями Junior, Middle і Senior.
        </p>
      </div>

      <Card>
        <CardContent className="space-y-4 p-4 sm:p-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                placeholder="Пошук за назвою або темою…"
                className="pl-9"
                aria-label="Пошук навчальних матеріалів"
              />
            </div>

            {user && activeLevel !== user.target_level && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  updateFilters({
                    category: activeCategory,
                    level: user.target_level,
                  })
                }
              >
                Мій рівень ({user.target_level.toUpperCase()})
              </Button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="mr-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Напрям:
            </span>
            <Button
              size="sm"
              variant={!activeCategory ? "default" : "outline"}
              onClick={() => updateFilters({ level: activeLevel })}
            >
              Усі напрями
            </Button>
            {categories.map((cat) => (
              <Button
                key={cat.slug}
                size="sm"
                variant={activeCategory === cat.slug ? "default" : "outline"}
                onClick={() =>
                  updateFilters({ category: cat.slug, level: activeLevel })
                }
              >
                {cat.name}
                <span className="ml-1.5 text-xs tabular-nums opacity-75">
                  {cat.materials_count}
                </span>
              </Button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="mr-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Рівень:
            </span>
            <Button
              size="sm"
              variant={!activeLevel ? "default" : "outline"}
              onClick={() => updateFilters({ category: activeCategory })}
            >
              Усі рівні
            </Button>
            {LEVELS.map((lvl) => (
              <Button
                key={lvl.value}
                size="sm"
                variant={activeLevel === lvl.value ? "default" : "outline"}
                onClick={() =>
                  updateFilters({
                    category: activeCategory,
                    level: lvl.value,
                  })
                }
              >
                {lvl.label}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      {error ? (
        <Card>
          <CardContent className="flex flex-col items-start gap-3 p-6">
            <p className="text-sm text-destructive">{error}</p>
            <Button variant="outline" size="sm" onClick={() => void loadCatalog()}>
              Спробувати ще раз
            </Button>
          </CardContent>
        </Card>
      ) : loading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, index) => (
            <Card key={index} className="animate-pulse">
              <CardHeader className="space-y-3">
                <div className="flex gap-2">
                  <div className="h-5 w-16 rounded bg-muted" />
                  <div className="h-5 w-16 rounded bg-muted" />
                </div>
                <div className="h-5 w-4/5 rounded bg-muted" />
                <div className="h-4 w-full rounded bg-muted" />
                <div className="h-4 w-2/3 rounded bg-muted" />
              </CardHeader>
            </Card>
          ))}
        </div>
      ) : filteredMaterials.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
            <BookOpen className="h-8 w-8 text-muted-foreground" />
            <div className="space-y-1">
              <p className="font-medium">Матеріали за обраними фільтрами не знайдено</p>
              <p className="text-sm text-muted-foreground">
                Спробуйте змінити напрям, рівень або пошуковий запит.
              </p>
            </div>
            {hasActiveFilters && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  setSearchQuery("");
                  updateFilters({});
                }}
              >
                Скинути фільтри
              </Button>
            )}
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filteredMaterials.map((item) => (
            <Link
              key={item.id}
              href={`/materials/${item.id}`}
              className="group block h-full"
            >
              <Card className="flex h-full flex-col transition-colors group-hover:border-primary/50">
                <CardHeader className="flex-1 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant="secondary">{item.category_name}</Badge>
                      <Badge
                        variant={levelBadgeVariant(item.level)}
                        className="uppercase"
                      >
                        {item.level}
                      </Badge>
                      {item.is_ai_generated && (
                        <Badge variant="default" className="gap-1">
                          <Sparkles className="h-3 w-3" />
                          AI
                        </Badge>
                      )}
                    </div>
                    <span className="inline-flex items-center gap-1 text-xs tabular-nums text-muted-foreground">
                      <Clock className="h-3.5 w-3.5" />~{item.reading_time_minutes} хв
                    </span>
                  </div>

                  <h2 className="text-base font-semibold leading-snug tracking-tight group-hover:underline">
                    {item.title}
                  </h2>

                  <CardDescription className="line-clamp-3 leading-relaxed">
                    {item.summary}
                  </CardDescription>
                </CardHeader>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export default function MaterialsPage() {
  return (
    <Suspense
      fallback={
        <div className="py-8 text-sm text-muted-foreground">
          Завантаження каталогу матеріалів…
        </div>
      }
    >
      <MaterialsCatalogContent />
    </Suspense>
  );
}
