import { BookOpen, CheckCircle2, MessageSquare, Sparkles } from "lucide-react";

import { HealthBadge } from "@/components/health-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

const MODULES = [
  {
    title: "Навчальні матеріали",
    description:
      "Структуровані конспекти за категоріями Python, SQL, Docker та рівнями Junior / Middle / Senior.",
    icon: BookOpen,
    phase: "Фаза 3",
  },
  {
    title: "AI IT-Чат (RAG)",
    description:
      "Відповіді на технічні питання на основі бази знань платформи через LangChain + Gemini + pgvector.",
    icon: MessageSquare,
    phase: "Фаза 4",
  },
  {
    title: "Тести з поясненням помилок",
    description:
      "Single-choice тести з миттєвим розбором хибної відповіді від ШІ та збереженням історії у профілі.",
    icon: CheckCircle2,
    phase: "Фаза 5",
  },
  {
    title: "Динамічна ШІ-генерація",
    description:
      "Персоналізовані матеріали й тести під твій рівень і теми, де раніше траплялись помилки.",
    icon: Sparkles,
    phase: "Фаза 6",
  },
];

export default function HomePage() {
  return (
    <div className="space-y-8">
      <section className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge>Фаза 1 готова</Badge>
          <Badge variant="secondary">Python</Badge>
          <Badge variant="secondary">SQL</Badge>
          <Badge variant="secondary">Docker</Badge>
        </div>
        <h1 className="text-3xl font-bold tracking-tight">
          Платформа підготовки ІТ-розробників із RAG-ментором
        </h1>
        <p className="max-w-2xl text-muted-foreground">
          Вивчай теорію за категоріями, проходь адаптивні тести за рівнями та
          отримуй миттєві пояснення помилок від Gemini зі збереженням повної
          історії навчання.
        </p>
        <div className="flex gap-3">
          <Button disabled>Почати навчання (Фаза 3)</Button>
          <Button variant="outline" disabled>
            Увійти в кабінет (Фаза 2)
          </Button>
        </div>
      </section>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Статус інфраструктури</CardTitle>
          <CardDescription>
            Перевірка підключення Frontend до FastAPI, PostgreSQL (`pgvector`) і
            Redis
          </CardDescription>
        </CardHeader>
        <CardContent>
          <HealthBadge />
        </CardContent>
      </Card>

      <section className="grid gap-4 md:grid-cols-2">
        {MODULES.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.title}>
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Icon className="h-4 w-4 text-primary" />
                    {item.title}
                  </CardTitle>
                  <Badge variant="outline">{item.phase}</Badge>
                </div>
                <CardDescription>{item.description}</CardDescription>
              </CardHeader>
            </Card>
          );
        })}
      </section>
    </div>
  );
}
