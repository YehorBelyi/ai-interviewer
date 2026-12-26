import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface MarkdownContentProps {
  content: string;
}

export function MarkdownContent({ content }: MarkdownContentProps) {
  return (
    <div className="space-y-4 text-[15px] leading-7 text-foreground">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => (
            <h1 className="mt-2 scroll-m-20 text-2xl font-bold tracking-tight sm:text-3xl">
              {children}
            </h1>
          ),
          h2: ({ children }) => (
            <h2 className="mb-3 mt-10 scroll-m-20 border-b pb-2 text-xl font-semibold tracking-tight first:mt-0">
              {children}
            </h2>
          ),
          h3: ({ children }) => (
            <h3 className="mb-2 mt-7 scroll-m-20 text-lg font-semibold tracking-tight">
              {children}
            </h3>
          ),
          p: ({ children }) => (
            <p className="max-w-[70ch] leading-7">{children}</p>
          ),
          ul: ({ children }) => (
            <ul className="my-3 max-w-[70ch] list-disc space-y-1.5 pl-6">
              {children}
            </ul>
          ),
          ol: ({ children }) => (
            <ol className="my-3 max-w-[70ch] list-decimal space-y-1.5 pl-6">
              {children}
            </ol>
          ),
          li: ({ children }) => <li className="leading-7">{children}</li>,
          blockquote: ({ children }) => (
            <blockquote className="my-5 max-w-[70ch] rounded-lg border border-primary/20 bg-accent/45 px-4 py-3.5 text-sm text-foreground/90 [&>p]:m-0">
              {children}
            </blockquote>
          ),
          a: ({ children, href }) => (
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              className="font-medium underline underline-offset-4 hover:text-primary"
            >
              {children}
            </a>
          ),
          hr: () => <hr className="my-6 border-border" />,
          table: ({ children }) => (
            <div className="my-4 overflow-x-auto rounded-lg border">
              <table className="w-full border-collapse text-left text-sm">
                {children}
              </table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="bg-muted/70 font-semibold">{children}</thead>
          ),
          th: ({ children }) => (
            <th className="border-b px-4 py-2.5 text-foreground">{children}</th>
          ),
          td: ({ children }) => (
            <td className="border-b px-4 py-2.5 align-top last:border-b-0">
              {children}
            </td>
          ),
          pre: ({ children }) => (
            <pre className="my-4 overflow-x-auto rounded-lg border bg-slate-950 p-4 text-sm leading-relaxed text-slate-50 [&_code]:bg-transparent [&_code]:p-0 [&_code]:text-inherit">
              {children}
            </pre>
          ),
          code: ({ children }) => (
            <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-[0.875em]">
              {children}
            </code>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
