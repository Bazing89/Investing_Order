import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import Markdown from "markdown-to-jsx/react";
import type { ChatSource } from "../../types";
import { SourceList, describeSource, uniqueSources } from "./SourceList";

const CITATION_HREF = "#source-";
// code blocks (a fence starting a line, maybe indented in a list, to the closing fence or the end)
// and inline code
// are left exactly as written; the backend uses the same rule (chat.py CODE). Captured, so split
// puts the code parts at odd indexes.
const CODE = /((?:^|\n)[ \t]*(?:```|~~~)[\s\S]*?(?:\n[ \t]*(?:```|~~~)[^\n]*|$)|`[^`\n]*`)/;

const CITATION = /\[(\d{1,2})\](?![(:])/g;

// runs `change` on the parts of the reply outside code
function outsideCode(text: string, change: (part: string) => string): string {
  return text.split(CODE).map((part, i) => (i % 2 ? part : change(part))).join("");
}

// "[2]" (or "[2][3]") in the reply becomes a link the Markdown override turns into a citation
// badge, but only for numbers that match a source, and never inside code, an existing link
// "[2](...)" or a reference definition "[2]: ...".
export function linkCitations(text: string, ranks: { has(rank: number): boolean }): string {
  return outsideCode(text, part => part.replace(CITATION, (whole, n: string) => (
    ranks.has(Number(n)) ? `[${n}](${CITATION_HREF}${n})` : whole
  )));
}

/** The source numbers the reply actually cites, by the same rules as linkCitations. */
export function citedRanks(text: string, ranks: { has(rank: number): boolean }): Set<number> {
  const cited = new Set<number>();
  outsideCode(text, part => {
    for (const [, n] of part.matchAll(CITATION)) if (ranks.has(Number(n))) cited.add(Number(n));
    return part;
  });
  return cited;
}

interface Preview { rank: number; left: number; top: number; width: number; below: boolean }
const PREVIEW_WIDTH = 300;

// where the preview card goes: centered on the badge, kept on screen (narrower on a small phone),
// above it unless that's too close to the top
function placePreview(rank: number, badge: HTMLElement): Preview {
  const rect = badge.getBoundingClientRect();
  const width = Math.min(PREVIEW_WIDTH, window.innerWidth - 24);
  const left = Math.max(12, Math.min(rect.left + rect.width / 2 - width / 2, window.innerWidth - width - 12));
  const below = rect.top < 180;
  return { rank, left, top: below ? rect.bottom + 8 : rect.top - 8, width, below };
}

interface Props {
  content: string;
  sources?: ChatSource[];
}

/** An assistant reply: Markdown with inline [n] citations, and the sources it cites below. */
export function AnswerBody({ content, sources }: Props) {
  // starts collapsed so the answer reads first; clicking a citation or the arrow opens it
  const [expanded, setExpanded] = useState(false);
  const [highlighted, setHighlighted] = useState<number | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const previewId = useId();
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  // the card is fixed to the screen, so it closes instead of drifting when the page scrolls
  useEffect(() => {
    if (!preview) return;
    const close = () => setPreview(null);
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") close(); };
    window.addEventListener("scroll", close, true);
    window.addEventListener("resize", close);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("scroll", close, true);
      window.removeEventListener("resize", close);
      window.removeEventListener("keydown", onKey);
    };
  }, [preview]);

  const shown = useMemo(() => uniqueSources(sources ?? []), [sources]);
  const byRank = useMemo(() => new Map(shown.map(source => [source.rank, source])), [shown]);
  const cited = citedRanks(content, byRank);
  const citedSources = shown.filter(source => cited.has(source.rank));

  const options = useMemo(() => ({
    disableParsingRawHTML: true,
    forceBlock: true,
    forceWrapper: true,
    overrides: {
      // an image in a reply could be a tracking pixel planted by a document, so none load
      img: { component: () => null },
      a: {
        component: ({ href, children, ...rest }: { href?: string; children?: ReactNode }) => {
          const rank = href?.startsWith(CITATION_HREF) ? Number(href.slice(CITATION_HREF.length)) : NaN;
          const source = byRank.get(rank);
          if (!source) {
            // outside links open in a new tab; in-app "#/..." links stay in this one
            const newTab = href?.startsWith("#") ? {} : { target: "_blank", rel: "noopener noreferrer" };
            return <a {...rest} href={href} {...newTab}>{children}</a>;
          }
          const { title } = describeSource(source);
          const show = (event: { currentTarget: HTMLElement }) => setPreview(placePreview(rank, event.currentTarget));
          const hide = (event: { type: string; currentTarget: HTMLElement }) => {
            // moving the mouse off a badge that has keyboard focus keeps its preview open
            if (event.type === "mouseleave" && document.activeElement === event.currentTarget) return;
            setPreview(open => (open?.rank === rank ? null : open));
          };
          return (
            <button
              type="button"
              className="citation"
              aria-label={`Source ${rank}: ${title}`}
              aria-describedby={previewId}
              onMouseEnter={show}
              onFocus={show}
              onMouseLeave={hide}
              onBlur={hide}
              onClick={() => {
                setPreview(null);
                setExpanded(true);
                setHighlighted(rank);
                clearTimeout(timer.current);
                timer.current = setTimeout(() => setHighlighted(null), 1600);
              }}
            >
              {rank}
            </button>
          );
        },
      },
    },
  }), [byRank, previewId]);

  const previewed = preview ? byRank.get(preview.rank) : undefined;
  const label = previewed && describeSource(previewed);
  return (
    <>
      <Markdown className="chat-markdown" options={options}>{linkCitations(content, byRank)}</Markdown>
      {citedSources.length > 0 && (
        <SourceList sources={citedSources} expanded={expanded} onToggle={() => setExpanded(open => !open)} highlighted={highlighted} />
      )}
      {preview && previewed && label && createPortal(
        <div
          id={previewId}
          role="tooltip"
          className={`citation-preview${preview.below ? " citation-preview--below" : ""}`}
          style={{ left: preview.left, top: preview.top, width: preview.width }}
        >
          <span className="citation-preview__top">
            <span className="source-card__index">{previewed.rank}</span>
            <span className="citation-preview__kind">{label.kind}</span>
          </span>
          <span className="citation-preview__title">{label.title}</span>
          {previewed.excerpt && <span className="citation-preview__excerpt">{previewed.excerpt}</span>}
        </div>,
        document.body,
      )}
    </>
  );
}
