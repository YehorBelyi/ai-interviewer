"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  MessageSquare,
  Plus,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";

import { AuthGuard } from "@/components/auth-guard";
import { useAuth } from "@/components/auth-provider";
import { MarkdownContent } from "@/components/markdown-content";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  type ChatMessage,
  type ChatSession,
  createChatSession,
  deleteChatSession,
  fetchChatSession,
  fetchChatSessions,
  sendChatMessage,
} from "@/lib/api";

const STARTER_PROMPTS = [
  {
    topic: "Python",
    text: "Поясни різницю між mutable і immutable типами та чому небезпечний дефолтний список.",
  },
  {
    topic: "SQL",
    text: "Як працює MVCC у PostgreSQL і чим READ COMMITTED відрізняється від REPEATABLE READ?",
  },
  {
    topic: "Docker",
    text: "Навіщо потрібні multi-stage збірки у Dockerfile та healthcheck у Docker Compose?",
  },
];

function ChatWorkspace() {
  const { user } = useAuth();
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const loadSessions = useCallback(async () => {
    setLoadingSessions(true);
    setError(null);
    try {
      const data = await fetchChatSessions();
      setSessions(data);
      if (data.length > 0 && activeSessionId === null) {
        setActiveSessionId(data[0].id);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Не вдалося завантажити список діалогів."
      );
    } finally {
      setLoadingSessions(false);
    }
  }, [activeSessionId]);

  useEffect(() => {
    void loadSessions();
    // Load initial session list once on mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (activeSessionId === null) {
      setMessages([]);
      return;
    }

    let cancelled = false;
    setLoadingMessages(true);
    fetchChatSession(activeSessionId)
      .then((detail) => {
        if (!cancelled) {
          setMessages(detail.messages);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Не вдалося завантажити історію діалогу."
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingMessages(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [activeSessionId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function handleNewSession() {
    setError(null);
    try {
      const created = await createChatSession();
      const summary: ChatSession = {
        id: created.id,
        title: created.title,
        created_at: created.created_at,
      };
      setSessions((prev) => [summary, ...prev]);
      setActiveSessionId(created.id);
      setMessages([]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не вдалося створити діалог."
      );
    }
  }

  async function handleDeleteSession(sessionId: number) {
    setError(null);
    try {
      await deleteChatSession(sessionId);
      setSessions((prev) => {
        const remaining = prev.filter((item) => item.id !== sessionId);
        if (activeSessionId === sessionId) {
          setActiveSessionId(remaining[0]?.id ?? null);
          setMessages([]);
        }
        return remaining;
      });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Не вдалося видалити діалог."
      );
    }
  }

  async function submitMessage(rawText: string) {
    const content = rawText.trim();
    if (!content || sending) {
      return;
    }

    setError(null);
    setSending(true);
    setDraft("");

    let targetSessionId = activeSessionId;
    const optimisticId = -Date.now();

    try {
      if (targetSessionId === null) {
        const created = await createChatSession();
        targetSessionId = created.id;
        setSessions((prev) => [
          {
            id: created.id,
            title: created.title,
            created_at: created.created_at,
          },
          ...prev,
        ]);
        setActiveSessionId(created.id);
      }

      const optimisticMsg: ChatMessage = {
        id: optimisticId,
        session_id: targetSessionId,
        role: "user",
        content,
        sources: [],
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, optimisticMsg]);

      const turn = await sendChatMessage(targetSessionId, content);
      setMessages((prev) => [
        ...prev.filter((item) => item.id !== optimisticId),
        turn.user_message,
        turn.assistant_message,
      ]);
      setSessions((prev) =>
        prev.map((item) =>
          item.id === turn.session_id
            ? { ...item, title: turn.session_title }
            : item
        )
      );
    } catch (err) {
      setMessages((prev) => prev.filter((item) => item.id !== optimisticId));
      setDraft(content);
      setError(
        err instanceof Error
          ? err.message
          : "Не вдалося отримати відповідь від AI-ментора."
      );
    } finally {
      setSending(false);
    }
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submitMessage(draft);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
            AI-ментор
          </h1>
          <p className="text-sm text-muted-foreground">
            Ставте технічні питання — відповіді спираються на навчальні матеріали
            платформи з посиланнями на джерела.
          </p>
        </div>
        {user && (
          <Badge variant="secondary" className="uppercase">
            Рівень: {user.target_level}
          </Badge>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-[260px_1fr]">
        <aside className="flex flex-col gap-3">
          <Button onClick={() => void handleNewSession()} className="w-full gap-2">
            <Plus className="h-4 w-4" />
            Новий діалог
          </Button>

          <Card className="flex-1">
            <CardContent className="p-2">
              {loadingSessions ? (
                <div className="space-y-2 p-2">
                  <div className="h-8 animate-pulse rounded bg-muted" />
                  <div className="h-8 animate-pulse rounded bg-muted" />
                </div>
              ) : sessions.length === 0 ? (
                <div className="flex flex-col items-center gap-2 px-3 py-8 text-center text-xs text-muted-foreground">
                  <MessageSquare className="h-5 w-5" />
                  <span>Історія діалогів порожня</span>
                </div>
              ) : (
                <ul className="space-y-1">
                  {sessions.map((session) => {
                    const isActive = session.id === activeSessionId;
                    return (
                      <li
                        key={session.id}
                        className={`group flex items-center justify-between gap-1 rounded-md px-2.5 py-2 text-sm transition-colors ${
                          isActive
                            ? "bg-secondary font-medium text-foreground"
                            : "text-muted-foreground hover:bg-muted hover:text-foreground"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => {
                            setError(null);
                            setActiveSessionId(session.id);
                          }}
                          className="min-w-0 flex-1 truncate text-left"
                          title={session.title}
                        >
                          {session.title}
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDeleteSession(session.id)}
                          aria-label={`Видалити діалог ${session.title}`}
                          className="rounded p-1 text-muted-foreground opacity-70 transition hover:bg-background hover:text-destructive hover:opacity-100"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </CardContent>
          </Card>
        </aside>

        <Card className="flex min-h-[540px] flex-col">
          <CardContent className="flex flex-1 flex-col gap-4 p-4 sm:p-5">
            <div className="flex-1 space-y-4 overflow-y-auto pr-1">
              {loadingMessages ? (
                <div className="py-12 text-center text-sm text-muted-foreground">
                  Завантаження історії діалогу…
                </div>
              ) : messages.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center gap-6 py-8 text-center">
                  <div className="space-y-2">
                    <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-secondary">
                      <Sparkles className="h-5 w-5 text-primary" />
                    </div>
                    <h2 className="text-lg font-semibold">
                      Чим допомогти у підготовці?
                    </h2>
                    <p className="max-w-md text-sm text-muted-foreground">
                      Оберіть одне зі стартових питань або напишіть власне з
                      Python, SQL чи Docker.
                    </p>
                  </div>

                  <div className="grid w-full max-w-2xl gap-2 sm:grid-cols-3">
                    {STARTER_PROMPTS.map((prompt) => (
                      <button
                        key={prompt.topic}
                        type="button"
                        disabled={sending}
                        onClick={() => void submitMessage(prompt.text)}
                        className="rounded-lg border p-3 text-left text-xs transition-colors hover:border-primary/50 hover:bg-muted/50"
                      >
                        <div className="mb-1 font-semibold text-foreground">
                          {prompt.topic}
                        </div>
                        <div className="line-clamp-3 text-muted-foreground">
                          {prompt.text}
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex flex-col gap-2 ${
                      msg.role === "user" ? "items-end" : "items-start"
                    }`}
                  >
                    <div
                      className={`max-w-[88%] rounded-xl px-4 py-3 text-sm ${
                        msg.role === "user"
                          ? "bg-primary text-primary-foreground"
                          : "border bg-muted/40 text-foreground"
                      }`}
                    >
                      {msg.role === "user" ? (
                        <p className="whitespace-pre-wrap leading-relaxed">
                          {msg.content}
                        </p>
                      ) : (
                        <MarkdownContent content={msg.content} />
                      )}
                    </div>

                    {msg.role === "assistant" && msg.sources.length > 0 && (
                      <div className="flex max-w-[88%] flex-wrap items-center gap-1.5 pl-1">
                        <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
                          <BookOpen className="h-3.5 w-3.5" />
                          Джерела з бази знань:
                        </span>
                        {msg.sources.map((src) => (
                          <Link
                            key={`${msg.id}-${src.material_id}`}
                            href={`/materials/${src.material_id}`}
                            className="inline-flex items-center gap-1 rounded-md border bg-background px-2 py-0.5 text-xs transition-colors hover:border-primary/50 hover:bg-muted"
                          >
                            <span className="font-medium">{src.category_name}</span>
                            <span className="text-muted-foreground">·</span>
                            <span className="max-w-[200px] truncate">
                              {src.title}
                            </span>
                            <span className="uppercase text-muted-foreground">
                              ({src.level})
                            </span>
                          </Link>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}

              {sending && (
                <div className="flex items-start">
                  <div className="rounded-xl border bg-muted/40 px-4 py-3 text-sm text-muted-foreground">
                    AI-ментор аналізує базу знань…
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {error && (
              <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {error}
              </div>
            )}

            <form
              onSubmit={(event) => {
                event.preventDefault();
                void submitMessage(draft);
              }}
              className="flex items-end gap-2 border-t pt-3"
            >
              <textarea
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={handleKeyDown}
                rows={2}
                placeholder="Напишіть технічне питання… (Enter — надіслати, Shift+Enter — новий рядок)"
                aria-label="Питання до AI-ментора"
                className="flex-1 resize-none rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring disabled:opacity-50"
                disabled={sending}
              />
              <Button
                type="submit"
                disabled={sending || !draft.trim()}
                className="h-10 gap-1.5"
              >
                <Send className="h-4 w-4" />
                Надіслати
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export default function ChatPage() {
  return (
    <AuthGuard>
      <ChatWorkspace />
    </AuthGuard>
  );
}
