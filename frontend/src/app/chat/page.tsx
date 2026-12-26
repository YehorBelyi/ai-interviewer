"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  MessageSquare,
  PanelLeft,
  Plus,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";

import { AuthGuard } from "@/components/auth-guard";
import { useAuth } from "@/components/auth-provider";
import { MarkdownContent } from "@/components/markdown-content";
import { Badge, levelBadgeVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
  const [desktopSidebarOpen, setDesktopSidebarOpen] = useState(true);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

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

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) {
      return;
    }
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 144)}px`;
  }, [draft]);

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
      setMobileSidebarOpen(false);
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

  function handleSelectSession(sessionId: number) {
    setError(null);
    setActiveSessionId(sessionId);
    setMobileSidebarOpen(false);
  }

  function handleToggleSidebar() {
    if (window.matchMedia("(min-width: 768px)").matches) {
      setDesktopSidebarOpen((prev) => !prev);
    } else {
      setMobileSidebarOpen((prev) => !prev);
    }
  }

  const activeSession = sessions.find((item) => item.id === activeSessionId);

  function renderSessionList() {
    if (loadingSessions) {
      return (
        <div className="space-y-2 p-2">
          <div className="h-9 animate-pulse rounded-md bg-muted" />
          <div className="h-9 animate-pulse rounded-md bg-muted" />
          <div className="h-9 animate-pulse rounded-md bg-muted" />
        </div>
      );
    }

    if (sessions.length === 0) {
      return (
        <div className="flex flex-col items-center gap-2 px-3 py-10 text-center text-xs text-muted-foreground">
          <MessageSquare className="h-5 w-5" />
          <span>Історія діалогів порожня</span>
        </div>
      );
    }

    return (
      <ul className="space-y-1">
        {sessions.map((session) => {
          const isActive = session.id === activeSessionId;
          return (
            <li
              key={session.id}
              className={`group flex items-center justify-between gap-1 rounded-lg px-2.5 py-2 text-sm transition-colors ${
                isActive
                  ? "bg-secondary font-medium text-foreground"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground"
              }`}
            >
              <button
                type="button"
                onClick={() => handleSelectSession(session.id)}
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
    );
  }

  return (
    <div className="relative flex h-full w-full overflow-hidden bg-background">
      {desktopSidebarOpen && (
        <aside className="hidden w-72 shrink-0 flex-col border-r bg-muted/20 md:flex">
          <div className="border-b p-3">
            <Button
              onClick={() => void handleNewSession()}
              className="w-full justify-start gap-2"
            >
              <Plus className="h-4 w-4" />
              Новий діалог
            </Button>
          </div>

          <div className="flex-1 overflow-y-auto px-2 py-2">
            {renderSessionList()}
          </div>

          {user && (
            <div className="border-t px-4 py-3 text-xs text-muted-foreground">
              Цільовий рівень:{" "}
              <span className="font-semibold uppercase text-foreground">
                {user.target_level}
              </span>
            </div>
          )}
        </aside>
      )}

      {mobileSidebarOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileSidebarOpen(false)}
            aria-hidden="true"
          />
          <aside className="fixed inset-y-0 left-0 z-50 flex w-72 max-w-[84vw] flex-col border-r bg-background shadow-xl">
            <div className="flex h-14 items-center justify-between border-b px-4">
              <span className="text-sm font-semibold">Діалоги</span>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setMobileSidebarOpen(false)}
                aria-label="Закрити панель діалогів"
                className="h-8 w-8 p-0"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>

            <div className="border-b p-3">
              <Button
                onClick={() => void handleNewSession()}
                className="w-full justify-start gap-2"
              >
                <Plus className="h-4 w-4" />
                Новий діалог
              </Button>
            </div>

            <div className="flex-1 overflow-y-auto px-2 py-2">
              {renderSessionList()}
            </div>

            {user && (
              <div className="border-t px-4 py-3 text-xs text-muted-foreground">
                Цільовий рівень:{" "}
                <span className="font-semibold uppercase text-foreground">
                  {user.target_level}
                </span>
              </div>
            )}
          </aside>
        </div>
      )}

      <section className="flex h-full min-w-0 flex-1 flex-col">
        <div className="flex h-12 shrink-0 items-center justify-between gap-2 border-b px-3 sm:px-6">
          <div className="flex min-w-0 items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={handleToggleSidebar}
              aria-label="Перемкнути панель діалогів"
              className="h-8 w-8 shrink-0 p-0"
            >
              <PanelLeft className="h-4 w-4" />
            </Button>
            <h1 className="truncate text-sm font-medium">
              {activeSession ? activeSession.title : "AI-ментор"}
            </h1>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleNewSession()}
              className="h-8 gap-1 px-2.5 md:hidden"
              aria-label="Новий діалог"
            >
              <Plus className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Новий</span>
            </Button>
            {user && (
              <Badge
                variant={levelBadgeVariant(user.target_level)}
                className="uppercase"
              >
                {user.target_level}
              </Badge>
            )}
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-6 sm:px-6">
          <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col lg:max-w-4xl">
            {loadingMessages ? (
              <div className="my-auto py-12 text-center text-sm text-muted-foreground">
                Завантаження історії діалогу…
              </div>
            ) : messages.length === 0 ? (
              <div className="my-auto flex flex-col items-center justify-center gap-6 py-8 text-center">
                <div className="space-y-2">
                  <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-secondary">
                    <Sparkles className="h-5 w-5 text-primary" />
                  </div>
                  <h2 className="text-2xl font-semibold tracking-tight">
                    Чим допомогти у підготовці?
                  </h2>
                  <p className="max-w-md text-sm text-muted-foreground">
                    Ставте технічні питання — відповіді спираються на навчальні
                    матеріали платформи з посиланнями на джерела.
                  </p>
                </div>

                <div className="grid w-full gap-3 sm:grid-cols-3">
                  {STARTER_PROMPTS.map((prompt) => (
                    <button
                      key={prompt.topic}
                      type="button"
                      disabled={sending}
                      onClick={() => void submitMessage(prompt.text)}
                      className="rounded-xl border bg-background p-4 text-left text-xs transition-colors hover:border-primary/50 hover:bg-muted/50"
                    >
                      <div className="mb-1.5 text-sm font-semibold text-foreground">
                        {prompt.topic}
                      </div>
                      <div className="line-clamp-3 leading-relaxed text-muted-foreground">
                        {prompt.text}
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-6">
                {messages.map((msg) =>
                  msg.role === "user" ? (
                    <div key={msg.id} className="flex justify-end">
                      <div className="max-w-[88%] rounded-2xl bg-primary px-4 py-2.5 text-sm text-primary-foreground shadow-sm sm:max-w-[75%]">
                        <p className="whitespace-pre-wrap leading-relaxed">
                          {msg.content}
                        </p>
                      </div>
                    </div>
                  ) : (
                    <div
                      key={msg.id}
                      className="flex w-full min-w-0 items-start gap-3"
                    >
                      <div className="hidden h-8 w-8 shrink-0 items-center justify-center rounded-full border bg-secondary sm:flex">
                        <Sparkles className="h-4 w-4 text-primary" />
                      </div>
                      <div className="min-w-0 flex-1 space-y-3">
                        <MarkdownContent content={msg.content} />

                        {msg.sources.length > 0 && (
                          <div className="flex flex-wrap items-center gap-1.5 pt-1">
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
                                <span className="font-medium">
                                  {src.category_name}
                                </span>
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
                    </div>
                  )
                )}

                {sending && (
                  <div className="flex w-full min-w-0 items-start gap-3">
                    <div className="hidden h-8 w-8 shrink-0 items-center justify-center rounded-full border bg-secondary sm:flex">
                      <Sparkles className="h-4 w-4 animate-pulse text-primary" />
                    </div>
                    <div className="py-1.5 text-sm text-muted-foreground">
                      AI-ментор аналізує базу знань…
                    </div>
                  </div>
                )}
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        </div>

        <div className="shrink-0 border-t bg-background/95 px-3 py-3 backdrop-blur sm:px-6 sm:py-4">
          <div className="mx-auto w-full max-w-3xl space-y-2 lg:max-w-4xl">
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
              className="flex items-end gap-2 rounded-2xl border bg-muted/30 p-2 shadow-sm transition-colors focus-within:border-ring focus-within:bg-background"
            >
              <textarea
                ref={textareaRef}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={handleKeyDown}
                rows={1}
                placeholder="Напишіть технічне питання… (Enter — надіслати, Shift+Enter — новий рядок)"
                aria-label="Питання до AI-ментора"
                className="max-h-36 min-h-[40px] flex-1 resize-none bg-transparent px-2 py-2 text-sm placeholder:text-muted-foreground focus:outline-none disabled:opacity-50"
                disabled={sending}
              />
              <Button
                type="submit"
                disabled={sending || !draft.trim()}
                className="h-10 shrink-0 gap-1.5 rounded-xl px-3 sm:px-4"
                aria-label="Надіслати"
              >
                <Send className="h-4 w-4" />
                <span className="hidden sm:inline">Надіслати</span>
              </Button>
            </form>
          </div>
        </div>
      </section>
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
