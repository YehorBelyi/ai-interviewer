"use client";

import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Loader2,
  RotateCcw,
  Sparkles,
  XCircle,
} from "lucide-react";

import { useAuth } from "@/components/auth-provider";
import { MarkdownContent } from "@/components/markdown-content";
import { Badge, levelBadgeVariant } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  type AttemptAnswer,
  type TestAttemptDetail,
  type TestDetail,
  fetchTestById,
  startTestAttempt,
  submitAttemptAnswer,
} from "@/lib/api";

const OPTION_LETTERS = ["A", "B", "C", "D"];

function renderInlineCode(text: string) {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="rounded bg-muted px-1.5 py-0.5 font-mono text-[0.9em]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

export default function TestRunnerPage() {
  const params = useParams<{ id: string }>();
  const rawId = Array.isArray(params?.id) ? params.id[0] : params?.id;
  const testId = rawId ? Number(rawId) : Number.NaN;

  const { user, loading: authLoading } = useAuth();

  const [test, setTest] = useState<TestDetail | null>(null);
  const [attempt, setAttempt] = useState<TestAttemptDetail | null>(null);
  const [answersMap, setAnswersMap] = useState<Map<number, AttemptAnswer>>(
    () => new Map()
  );
  const [activeIndex, setActiveIndex] = useState(0);
  const [selectedOption, setSelectedOption] = useState<number | null>(null);
  const [showSummary, setShowSummary] = useState(false);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [restarting, setRestarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const syncAttemptState = useCallback(
    (testData: TestDetail, attemptData: TestAttemptDetail) => {
      const nextMap = new Map<number, AttemptAnswer>();
      for (const ans of attemptData.answers) {
        nextMap.set(ans.question_id, ans);
      }
      setAttempt(attemptData);
      setAnswersMap(nextMap);
      const firstUnanswered = testData.questions.findIndex(
        (q) => !nextMap.has(q.id)
      );
      setActiveIndex(firstUnanswered >= 0 ? firstUnanswered : 0);
      setSelectedOption(null);
      setShowSummary(false);
      setSubmitError(null);
    },
    []
  );

  useEffect(() => {
    if (authLoading) {
      return;
    }
    if (!Number.isInteger(testId) || testId <= 0) {
      setError("Тест не знайдено");
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    async function load() {
      try {
        const testData = await fetchTestById(testId);
        if (cancelled) {
          return;
        }
        setTest(testData);
        if (user) {
          const attemptData = await startTestAttempt(testId, false);
          if (!cancelled) {
            syncAttemptState(testData, attemptData);
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Не вдалося завантажити тест."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [authLoading, testId, user, syncAttemptState]);

  const currentQuestion = test?.questions[activeIndex] ?? null;
  const currentAnswer = currentQuestion
    ? answersMap.get(currentQuestion.id) ?? null
    : null;
  const answeredCount = answersMap.size;
  const totalQuestions = test?.questions.length ?? 0;
  const isAllAnswered = totalQuestions > 0 && answeredCount >= totalQuestions;
  const progressPercent =
    totalQuestions > 0 ? Math.round((answeredCount / totalQuestions) * 100) : 0;

  const score = useMemo(() => {
    let total = 0;
    answersMap.forEach((ans) => {
      if (ans.is_correct) {
        total += 1;
      }
    });
    return total;
  }, [answersMap]);

  async function handleSubmitAnswer() {
    if (!attempt || !currentQuestion || selectedOption === null || submitting) {
      return;
    }
    setSubmitting(true);
    setSubmitError(null);
    try {
      const result = await submitAttemptAnswer(
        attempt.id,
        currentQuestion.id,
        selectedOption
      );
      setAnswersMap((prev) => {
        const next = new Map(prev);
        next.set(result.answer.question_id, result.answer);
        return next;
      });
      setAttempt((prev) =>
        prev
          ? {
              ...prev,
              score: result.score,
              answered_count: result.answered_count,
              completed_at: result.completed_at,
            }
          : prev
      );
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Не вдалося зберегти відповідь. Спробуйте ще раз."
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRestart() {
    if (!test || restarting) {
      return;
    }
    setRestarting(true);
    setSubmitError(null);
    try {
      const fresh = await startTestAttempt(test.id, true);
      syncAttemptState(test, fresh);
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Не вдалося розпочати нову спробу."
      );
    } finally {
      setRestarting(false);
    }
  }

  function goToQuestion(index: number) {
    setActiveIndex(index);
    setSelectedOption(null);
    setSubmitError(null);
  }

  function handleNext() {
    if (!test) {
      return;
    }
    if (isAllAnswered) {
      setShowSummary(true);
      return;
    }
    const nextUnansweredAfter = test.questions.findIndex(
      (q, idx) => idx > activeIndex && !answersMap.has(q.id)
    );
    if (nextUnansweredAfter >= 0) {
      goToQuestion(nextUnansweredAfter);
      return;
    }
    const anyUnanswered = test.questions.findIndex((q) => !answersMap.has(q.id));
    if (anyUnanswered >= 0) {
      goToQuestion(anyUnanswered);
    }
  }

  if (loading || authLoading) {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="h-4 w-40 animate-pulse rounded bg-muted" />
        <Card className="animate-pulse">
          <CardContent className="space-y-4 p-6 sm:p-8">
            <div className="flex gap-2">
              <div className="h-5 w-16 rounded bg-muted" />
              <div className="h-5 w-16 rounded bg-muted" />
            </div>
            <div className="h-7 w-3/4 rounded bg-muted" />
            <div className="h-12 w-full rounded bg-muted" />
            <div className="h-12 w-full rounded bg-muted" />
            <div className="h-12 w-full rounded bg-muted" />
            <div className="h-12 w-full rounded bg-muted" />
          </CardContent>
        </Card>
      </div>
    );
  }

  if (error || !test) {
    return (
      <div className="mx-auto max-w-xl">
        <Card>
          <CardContent className="space-y-4 p-6 text-center">
            <h1 className="text-xl font-semibold">
              {error ?? "Тест не знайдено"}
            </h1>
            <p className="text-sm text-muted-foreground">
              Перевірте посилання або поверніться до каталогу тестів.
            </p>
            <Link href="/tests" className={buttonVariants({ size: "sm" })}>
              До каталогу тестів
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <Link
          href="/tests"
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          До каталогу тестів
        </Link>

        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="secondary">{test.category_name}</Badge>
            <Badge
              variant={levelBadgeVariant(test.level)}
              className="uppercase"
            >
              {test.level}
            </Badge>
            <span className="text-xs tabular-nums text-muted-foreground">
              {totalQuestions} питань
            </span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
            {test.title}
          </h1>
        </div>

        <Card>
          <CardContent className="space-y-4 p-6 sm:p-8">
            <h2 className="text-lg font-semibold">
              Увійдіть, щоб пройти тест і зберегти результати
            </h2>
            <p className="max-w-[65ch] text-sm leading-relaxed text-muted-foreground">
              Після авторизації ваші відповіді, прогрес та персональні
              пояснення помилок від AI-ментора автоматично зберігатимуться в
              особистому кабінеті.
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <Link href="/login" className={buttonVariants({ size: "default" })}>
                Увійти
              </Link>
              <Link
                href="/register"
                className={buttonVariants({ variant: "outline", size: "default" })}
              >
                Створити акаунт
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (showSummary) {
    const scorePercent =
      totalQuestions > 0 ? Math.round((score / totalQuestions) * 100) : 0;

    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <Link
          href="/tests"
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          До каталогу тестів
        </Link>

        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="secondary">{test.category_name}</Badge>
            <Badge
              variant={levelBadgeVariant(test.level)}
              className="uppercase"
            >
              {test.level}
            </Badge>
          </div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
            {test.title}
          </h1>
        </div>

        <Card>
          <CardContent className="space-y-5 p-6 sm:p-8">
            <div className="space-y-1">
              <p className="text-sm text-muted-foreground">Ваш результат</p>
              <p className="text-3xl font-bold tracking-tight tabular-nums">
                {score} з {totalQuestions} ({scorePercent}%)
              </p>
            </div>

            <div className="flex flex-wrap gap-3">
              <Button onClick={() => void handleRestart()} disabled={restarting}>
                {restarting ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                ) : (
                  <RotateCcw className="mr-2 h-4 w-4" />
                )}
                Пройти тест ще раз
              </Button>
              <Link
                href={`/materials?category=${test.category_slug}&level=${test.level}`}
                className={buttonVariants({ variant: "outline" })}
              >
                Матеріали за темою
              </Link>
              <Link
                href="/chat"
                className={buttonVariants({ variant: "outline" })}
              >
                Розібрати з AI-ментором
              </Link>
              <Link
                href="/tests"
                className={buttonVariants({ variant: "ghost" })}
              >
                Усі тести
              </Link>
            </div>
          </CardContent>
        </Card>

        <section className="space-y-4">
          <h2 className="text-xl font-semibold tracking-tight">
            Розбір відповідей
          </h2>

          {test.questions.map((question, idx) => {
            const ans = answersMap.get(question.id);
            if (!ans) {
              return null;
            }
            return (
              <Card key={question.id}>
                <CardContent className="space-y-4 p-5 sm:p-6">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-medium tabular-nums text-muted-foreground">
                      Питання {idx + 1} з {totalQuestions}
                    </span>
                    {ans.is_correct ? (
                      <Badge className="gap-1 border-emerald-200 bg-emerald-50 text-emerald-900">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Правильно
                      </Badge>
                    ) : (
                      <Badge className="gap-1 border-red-200 bg-red-50 text-red-900">
                        <XCircle className="h-3.5 w-3.5" />
                        Помилка
                      </Badge>
                    )}
                  </div>

                  <h3 className="text-base font-semibold leading-snug">
                    {renderInlineCode(question.question_text)}
                  </h3>

                  <div className="space-y-1.5 text-sm">
                    <p>
                      <span className="text-muted-foreground">Ваш вибір: </span>
                      <span
                        className={
                          ans.is_correct
                            ? "font-medium text-emerald-900"
                            : "font-medium text-red-900"
                        }
                      >
                        {OPTION_LETTERS[ans.selected_index]}.{" "}
                        {renderInlineCode(question.options[ans.selected_index])}
                      </span>
                    </p>
                    {!ans.is_correct && (
                      <p>
                        <span className="text-muted-foreground">
                          Правильна відповідь:{" "}
                        </span>
                        <span className="font-medium text-emerald-900">
                          {OPTION_LETTERS[ans.correct_index]}.{" "}
                          {renderInlineCode(question.options[ans.correct_index])}
                        </span>
                      </p>
                    )}
                  </div>

                  <div className="space-y-3 border-t pt-3 text-sm leading-relaxed text-foreground/90">
                    <p>{renderInlineCode(ans.base_explanation)}</p>
                    {ans.ai_explanation && (
                      <div className="min-w-0 space-y-2 rounded-lg border border-amber-200 bg-amber-50/70 p-4">
                        <p className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-950">
                          <Sparkles className="h-3.5 w-3.5" />
                          Пояснення AI-ментора
                        </p>
                        <MarkdownContent content={ans.ai_explanation} />
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </section>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/tests"
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="h-4 w-4" />
          До каталогу тестів
        </Link>

        <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground tabular-nums">
          <span>
            Відповідей: {answeredCount}/{totalQuestions}
          </span>
          <span>Правильних: {score}</span>
        </div>
      </div>

      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="secondary">{test.category_name}</Badge>
          <Badge
            variant={levelBadgeVariant(test.level)}
            className="uppercase"
          >
            {test.level}
          </Badge>
        </div>
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
          {test.title}
        </h1>

        <div className="space-y-2.5 pt-1">
          <div className="h-1.5 w-full overflow-hidden rounded-full bg-secondary">
            <div
              className="h-full rounded-full bg-primary transition-all duration-200"
              style={{ width: `${progressPercent}%` }}
            />
          </div>

          <div
            className="flex flex-wrap gap-2"
            role="tablist"
            aria-label="Навігація питаннями тесту"
          >
            {test.questions.map((question, idx) => {
              const ans = answersMap.get(question.id);
              const isActive = idx === activeIndex;
              let pillClass =
                "border-border bg-card text-muted-foreground hover:border-primary/50 hover:text-foreground";
              if (ans?.is_correct) {
                pillClass =
                  "border-emerald-300 bg-emerald-50 text-emerald-900";
              } else if (ans && !ans.is_correct) {
                pillClass = "border-red-300 bg-red-50 text-red-900";
              }
              if (isActive) {
                pillClass += " ring-2 ring-primary ring-offset-1";
              }
              return (
                <button
                  key={question.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  aria-label={`Питання ${idx + 1}`}
                  onClick={() => goToQuestion(idx)}
                  className={`inline-flex h-8 w-8 items-center justify-center rounded-md border text-xs font-semibold tabular-nums transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${pillClass}`}
                >
                  {idx + 1}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {currentQuestion && (
        <>
          <Card>
            <CardContent className="space-y-6 p-6 sm:p-8">
              <div className="space-y-2">
                <p className="text-xs font-medium tabular-nums text-muted-foreground">
                  Питання {activeIndex + 1} з {totalQuestions}
                </p>
                <h2 className="text-lg font-semibold leading-snug tracking-tight sm:text-xl">
                  {renderInlineCode(currentQuestion.question_text)}
                </h2>
              </div>

              <div className="space-y-2.5">
                {currentQuestion.options.map((optionText, optIdx) => {
                  const isAnswered = currentAnswer !== null;
                  const isCorrectOpt =
                    isAnswered && optIdx === currentAnswer.correct_index;
                  const isSelectedWrong =
                    isAnswered &&
                    optIdx === currentAnswer.selected_index &&
                    !currentAnswer.is_correct;
                  const isSelectedPending =
                    !isAnswered && selectedOption === optIdx;

                  let rowClass =
                    "border-border bg-background hover:border-primary/50 hover:bg-accent/40";
                  if (isSelectedPending) {
                    rowClass =
                      "border-primary bg-accent/60 ring-1 ring-primary";
                  } else if (isCorrectOpt) {
                    rowClass =
                      "border-emerald-300 bg-emerald-50 text-emerald-950";
                  } else if (isSelectedWrong) {
                    rowClass = "border-red-300 bg-red-50 text-red-950";
                  } else if (isAnswered) {
                    rowClass =
                      "border-border bg-muted/30 text-muted-foreground";
                  }

                  return (
                    <button
                      key={optIdx}
                      type="button"
                      disabled={isAnswered || submitting}
                      onClick={() => setSelectedOption(optIdx)}
                      aria-pressed={
                        isAnswered
                          ? optIdx === currentAnswer.selected_index
                          : selectedOption === optIdx
                      }
                      className={`flex w-full items-start gap-3 rounded-lg border px-4 py-3 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-default ${rowClass}`}
                    >
                      <span className="mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded border bg-card font-mono text-xs font-semibold text-foreground">
                        {OPTION_LETTERS[optIdx]}
                      </span>
                      <span className="flex-1 leading-relaxed">
                        {renderInlineCode(optionText)}
                      </span>
                      {isCorrectOpt && (
                        <span className="ml-2 inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-emerald-800">
                          <CheckCircle2 className="h-4 w-4" />
                          <span className="hidden sm:inline">
                            Правильна відповідь
                          </span>
                        </span>
                      )}
                      {isSelectedWrong && (
                        <span className="ml-2 inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-red-800">
                          <XCircle className="h-4 w-4" />
                          <span className="hidden sm:inline">Ваш вибір</span>
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>

              {submitError && (
                <div className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{submitError}</span>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => goToQuestion(Math.max(0, activeIndex - 1))}
                  disabled={activeIndex === 0}
                >
                  <ArrowLeft className="mr-1.5 h-4 w-4" />
                  Попереднє
                </Button>

                {!currentAnswer ? (
                  <Button
                    onClick={() => void handleSubmitAnswer()}
                    disabled={selectedOption === null || submitting}
                  >
                    {submitting && (
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    )}
                    {submitting ? "Перевірка…" : "Перевірити відповідь"}
                  </Button>
                ) : (
                  <Button onClick={handleNext}>
                    {isAllAnswered
                      ? "Переглянути підсумок тесту"
                      : "Наступне питання"}
                    <ArrowRight className="ml-1.5 h-4 w-4" />
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>

          {currentAnswer && (
            <section
              className={
                currentAnswer.is_correct
                  ? "space-y-2 rounded-xl border border-emerald-200 bg-emerald-50/70 p-5 sm:p-6"
                  : "space-y-4 rounded-xl border border-amber-200 bg-amber-50/70 p-5 sm:p-6"
              }
              aria-live="polite"
            >
              {currentAnswer.is_correct ? (
                <>
                  <h3 className="flex items-center gap-2 text-base font-semibold text-emerald-950">
                    <CheckCircle2 className="h-5 w-5 text-emerald-700" />
                    Відповідь правильна
                  </h3>
                  <p className="max-w-[68ch] text-sm leading-relaxed text-emerald-950/90">
                    {renderInlineCode(currentAnswer.base_explanation)}
                  </p>
                </>
              ) : (
                <>
                  <div className="space-y-2">
                    <h3 className="flex items-center gap-2 text-base font-semibold text-amber-950">
                      <AlertCircle className="h-5 w-5 text-amber-700" />
                      Розбір помилки
                    </h3>
                    <p className="max-w-[68ch] text-sm leading-relaxed text-amber-950/90">
                      {renderInlineCode(currentAnswer.base_explanation)}
                    </p>
                  </div>

                  {currentAnswer.ai_explanation && (
                    <div className="min-w-0 space-y-2 border-t border-amber-200/80 pt-4">
                      <p className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-950">
                        <Sparkles className="h-3.5 w-3.5" />
                        Пояснення AI-ментора
                      </p>
                      <MarkdownContent content={currentAnswer.ai_explanation} />
                    </div>
                  )}
                </>
              )}
            </section>
          )}
        </>
      )}
    </div>
  );
}
