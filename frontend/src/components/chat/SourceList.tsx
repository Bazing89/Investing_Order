import { useEffect, useId, useRef, useState } from "react";
import { downloadDocument } from "../../api/documents";
import { useAuthenticatedOperation } from "../../auth/useAuthenticatedApi";
import type { ChatSource } from "../../types";
import { Icon } from "../ui/Icon";

// A summary blends several documents (backend raptor.py), so it can't open as one file.
function isSummary(source: ChatSource): boolean {
  return (source.document_ids?.length ?? 1) > 1 || source.filename.startsWith("Summary:");
}

// Each rank is one section the model was given as [rank], so a saved reply that repeats a rank
// shows it once. Different sections can share a file and heading (long transcripts, summaries),
// so rank is the only safe key.
export function uniqueSources(sources: ChatSource[]): ChatSource[] {
  const byRank = new Map<number, ChatSource>();
  for (const source of sources) if (!byRank.has(source.rank)) byRank.set(source.rank, source);
  return [...byRank.values()].sort((a, b) => a.rank - b.rank);
}

const INTERVIEW = /^interview-[0-9a-f-]{36}\.\w+$/i;
const KINDS: Record<string, string> = { email: "Email", emails: "Email", transcript: "Meeting", meeting: "Meeting", qa: "Interview Q&A" };
const KIND = new RegExp(`^(${Object.keys(KINDS).join("|")})(?:[_\\- ]+\\d{1,3})?(?=[_\\- ]|$)`, "i");
const DATE = /(?:^|[_\- ])(\d{4}-\d{2}-\d{2})(?=[_\- ]|$)/;
const SMALL_WORDS = new Set(["a", "an", "and", "as", "at", "by", "for", "in", "of", "on", "or", "the", "to", "vs", "with"]);

function monthYear(date: string): string {
  const parsed = new Date(`${date}T00:00:00`);
  return Number.isNaN(parsed.getTime()) ? date : parsed.toLocaleDateString("en-US", { month: "short", year: "numeric" });
}

// "del norte lessons learned" -> "Del Norte Lessons Learned". Small words stay lowercase after
// the first word, and words that already have capitals (QA, McKinley) are left alone.
function titleCase(text: string): string {
  return text.split(" ").map((word, i) => {
    if (i > 0 && SMALL_WORDS.has(word.toLowerCase())) return word.toLowerCase();
    if (word !== word.toLowerCase()) return word;
    return word[0].toUpperCase() + word.slice(1);
  }).join(" ");
}

interface SourceDescription { kind: string; title: string; detail: string }

/**
 * A readable label for a source instead of its raw filename, for example
 * "Email_09_2022-03-21_del-norte-lessons-learned.md" -> Email · Mar 2022, "Del Norte Lessons Learned",
 * "transcript_2023-11-08_norwood_falls.md" -> Meeting · Nov 2023, "Norwood Falls",
 * "01_Emails_Staffing_and_Utilization.md" -> Email, "Staffing and Utilization".
 */
export function describeSource(source: ChatSource): SourceDescription {
  if (isSummary(source)) {
    const count = source.document_ids?.length ?? 0;
    return {
      kind: "Overview",
      title: count > 1 ? `Summary of ${count} documents` : "Summary",
      detail: source.filename.replace(/^Summary:\s*/, ""),
    };
  }
  if (INTERVIEW.test(source.filename)) {
    // the section is the interview question, which says far more than "Interview Transcript"
    const question = source.section.replace(/^next topic:\s*/i, "").trim();
    return { kind: "Interview", title: question || "Interview Transcript", detail: "" };
  }

  let name = source.filename.replace(/\.[a-z0-9]+$/i, "").replace(/^\d{1,3}[_\- ]+(?=\D)/, "");
  const date = name.match(DATE);
  if (date) name = name.replace(date[0], " ");
  let kind = "Document";
  let qa = false;
  const found = name.match(KIND);
  const rest = found ? name.slice(found[0].length).replace(/^[_\- ]+/, "") : "";
  // "Email_1234.md" has no real title after the kind, so it keeps its whole name
  if (found && rest && !/^\d+$/.test(rest)) {
    kind = KINDS[found[1].toLowerCase()];
    qa = kind === KINDS.qa;
    name = rest;
  }
  if (date) kind += ` · ${monthYear(date[1])}`;
  const words = name.replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim();
  const title = words ? titleCase(words) : source.filename;
  // a Q&A file holds many questions, so the question says more than the file's name
  const question = qa ? source.section.match(/^Q\d+[.:)]\s*(.+)/i)?.[1] : undefined;
  if (question) return { kind, title: question, detail: title };
  return { kind, title, detail: source.section };
}

interface Props {
  // already one per rank, in rank order (uniqueSources)
  sources: ChatSource[];
  expanded: boolean;
  onToggle: () => void;
  // the rank of the card an inline citation pointed at, flashed briefly
  highlighted?: number | null;
}

/** The documents an answer was built from: a collapsible strip of cards. Click one to download it. */
export function SourceList({ sources, expanded, onToggle, highlighted }: Props) {
  const run = useAuthenticatedOperation();
  const listId = useId();
  const [error, setError] = useState("");
  const cards = useRef(new Map<number, HTMLElement>());

  useEffect(() => {
    if (expanded && highlighted != null) cards.current.get(highlighted)?.scrollIntoView?.({ block: "nearest", behavior: window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }, [expanded, highlighted]);

  const preview = sources.slice(0, 2).map(source => describeSource(source).title).join(", ");

  async function open(source: ChatSource) {
    setError("");
    try {
      await run(token => downloadDocument(token, source.document_id, source.filename));
    } catch (err) {
      setError(err instanceof Error ? err.message : "That document couldn't be opened.");
    }
  }

  return (
    <div className="answer-sources">
      <button type="button" className="answer-sources__toggle" aria-expanded={expanded} aria-controls={listId} onClick={onToggle}>
        <span className="answer-sources__chevron"><Icon name="chevron" /></span>
        <span className="answer-sources__label">Sources</span>
        <span className="answer-sources__count">{sources.length}</span>
        {!expanded && <span className="answer-sources__preview">{preview}{sources.length > 2 ? ` +${sources.length - 2}` : ""}</span>}
      </button>
      <ol id={listId} className="answer-sources__grid" hidden={!expanded}>
        {sources.map(source => {
          const { kind, title, detail } = describeSource(source);
          const summary = isSummary(source);
          const body = (
            <>
              <span className="source-card__top">
                <span className="source-card__index">{source.rank}</span>
                <span className="source-card__kind">{kind}</span>
              </span>
              <span className="source-card__title">{title}</span>
              {detail && detail !== title && <span className="source-card__detail">{detail}</span>}
            </>
          );
          const className = ["source-card", summary && "source-card--summary",
            highlighted === source.rank && "source-card--flash"].filter(Boolean).join(" ");
          return (
            <li key={source.rank} ref={el => { if (el) cards.current.set(source.rank, el); else cards.current.delete(source.rank); }}>
              {summary ? (
                <div className={className} title={`Summarizes ${detail}`}>{body}</div>
              ) : (
                <button type="button" className={className} onClick={() => { void open(source); }} title={`Download ${source.filename}`}>
                  {body}
                </button>
              )}
            </li>
          );
        })}
      </ol>
      {error && <p className="answer-sources__error" role="alert">{error}</p>}
    </div>
  );
}
