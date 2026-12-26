"use client";

import Link from "next/link";
import { BookOpen, CheckCircle2, MessageSquare, Sparkles } from "lucide-react";

import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";

const FEATURES = [
  {
    title: "Структуровані матеріали",
    description:
      "Конспекти та практичні приклади з Python, SQL і Docker, впорядковані за рівнями Junior, Middle та Senior.",
    icon: BookOpen,
  },
  {
    title: "AI-ментор із базою знань",
    description:
      "Технічний чат, який відповідає з опорою на перевірені навчальні матеріали платформи та наводить джерела.",
    icon: MessageSquare,
  },
  {
    title: "Тести з розбором помилок",
    description:
      "Перевірка знань із миттєвим поясненням кожної хибної відповіді та збереженням результатів у кабінеті.",
    icon: CheckCircle2,
  },
  {
    title: "Персоналізоване навчання",
    description:
      "Генерація додаткових конспектів і тренувальних тестів під ваш цільовий рівень і теми, що потребують практики.",
    icon: Sparkles,
  },
];

const STEPS = [
  {
    title: "Обирайте напрям і рівень",
    description:
      "Налаштуйте профіль під ваш цільовий грейд — Junior, Middle або Senior.",
  },
  {
    title: "Вивчайте конспекти й перевіряйте знання",
    description:
      "Повторюйте ключові теми та відпрацьовуйте матеріал на практичних запитаннях.",
  },
  {
    title: "Аналізуйте помилки з AI-ментором",
    description:
      "Отримуйте миттєві пояснення, ставте уточнювальні питання та відстежуйте власний прогрес.",
  },
];

export default function HomePage() {
  const { user, loading } = useAuth();

  return (
    <div className="space-y-14 py-6">
      <section className="max-w-3xl space-y-6">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary">Python</Badge>
          <Badge variant="secondary">SQL</Badge>
          <Badge variant="secondary">Docker</Badge>
          <Badge variant="outline">Junior — Senior</Badge>
        </div>

        <h1 className="text-3xl font-bold tracking-tight sm:text-5xl sm:leading-[1.12]">
          Платформа підготовки ІТ-розробників із персональним AI-ментором
        </h1>

        <p className="max-w-[62ch] text-base leading-relaxed text-muted-foreground sm:text-lg">
          Вивчайте теорію за напрямами, проходьте тести відповідно до вашого
          рівня та отримуйте миттєвий розбір помилок зі збереженням історії
          підготовки.
        </p>

        <div className="flex flex-wrap gap-3 pt-1">
          {!loading && user ? (
            <>
              <Link href="/tests" className={buttonVariants({ size: "lg" })}>
                Пройти тестування
              </Link>
              <Link
                href="/chat"
                className={buttonVariants({ variant: "outline", size: "lg" })}
              >
                Запитати AI-ментора
              </Link>
              <Link
                href="/materials"
                className={buttonVariants({ variant: "ghost", size: "lg" })}
              >
                Перейти до матеріалів
              </Link>
            </>
          ) : (
            <>
              <Link
                href="/register"
                className={buttonVariants({ size: "lg" })}
              >
                Почати навчання
              </Link>
              <Link
                href="/tests"
                className={buttonVariants({ variant: "outline", size: "lg" })}
              >
                Пройти тестування
              </Link>
              <Link
                href="/materials"
                className={buttonVariants({ variant: "ghost", size: "lg" })}
              >
                Переглянути матеріали
              </Link>
            </>
          )}
        </div>
      </section>

      <section className="space-y-6">
        <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">
          Що входить у платформу
        </h2>
        <div className="grid gap-x-10 gap-y-8 md:grid-cols-2">
          {FEATURES.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="space-y-2 border-t pt-5">
                <h3 className="flex items-center gap-2.5 text-base font-semibold tracking-tight">
                  <Icon className="h-4 w-4 shrink-0 text-primary" />
                  {item.title}
                </h3>
                <p className="max-w-[60ch] text-sm leading-relaxed text-muted-foreground">
                  {item.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      <section className="space-y-6">
        <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">
          Як проходить підготовка
        </h2>
        <ol className="grid gap-x-8 gap-y-6 md:grid-cols-3">
          {STEPS.map((step) => (
            <li key={step.title} className="space-y-2 border-t pt-5">
              <h3 className="text-base font-semibold tracking-tight">
                {step.title}
              </h3>
              <p className="text-sm leading-relaxed text-muted-foreground">
                {step.description}
              </p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
