"use client";

import Link from "next/link";
import { BookOpen, CheckCircle2, MessageSquare, Sparkles } from "lucide-react";

import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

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
    number: "01",
    title: "Обирайте напрям і рівень",
    description:
      "Налаштуйте профіль під ваш цільовий грейд — Junior, Middle або Senior.",
  },
  {
    number: "02",
    title: "Вивчайте конспекти й тестуйтесь",
    description:
      "Повторюйте ключові теми та перевіряйте знання на практичних запитаннях.",
  },
  {
    number: "03",
    title: "Аналізуйте помилки з AI-ментором",
    description:
      "Отримуйте миттєві пояснення, ставте уточнювальні питання та відстежуйте прогрес.",
  },
];

export default function HomePage() {
  const { user, loading } = useAuth();

  return (
    <div className="space-y-12 py-4">
      <section className="space-y-5">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary">Python</Badge>
          <Badge variant="secondary">SQL</Badge>
          <Badge variant="secondary">Docker</Badge>
          <Badge variant="outline">Junior — Senior</Badge>
        </div>

        <h1 className="max-w-3xl text-3xl font-bold tracking-tight sm:text-4xl">
          Платформа підготовки ІТ-розробників із персональним AI-ментором
        </h1>

        <p className="max-w-2xl text-base text-muted-foreground">
          Вивчайте теорію за напрямами, проходьте тести відповідно до вашого
          рівня та отримуйте миттєвий розбір помилок зі збереженням історії
          підготовки.
        </p>

        <div className="flex flex-wrap gap-3 pt-1">
          {!loading && user ? (
            <>
              <Link href="/materials" className={buttonVariants({ size: "lg" })}>
                Перейти до матеріалів
              </Link>
              <Link
                href="/profile"
                className={buttonVariants({ variant: "outline", size: "lg" })}
              >
                Особистий кабінет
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
                href="/materials"
                className={buttonVariants({ variant: "outline", size: "lg" })}
              >
                Переглянути матеріали
              </Link>
            </>
          )}
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        {FEATURES.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.title}>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Icon className="h-4 w-4 text-primary" />
                  {item.title}
                </CardTitle>
                <CardDescription>{item.description}</CardDescription>
              </CardHeader>
            </Card>
          );
        })}
      </section>

      <section className="space-y-4">
        <h2 className="text-xl font-semibold tracking-tight">
          Як проходить підготовка
        </h2>
        <div className="grid gap-4 md:grid-cols-3">
          {STEPS.map((step) => (
            <Card key={step.number}>
              <CardHeader className="space-y-2">
                <span className="text-xs font-semibold tracking-wider text-muted-foreground">
                  {step.number}
                </span>
                <CardTitle className="text-base">{step.title}</CardTitle>
                <CardDescription>{step.description}</CardDescription>
              </CardHeader>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
