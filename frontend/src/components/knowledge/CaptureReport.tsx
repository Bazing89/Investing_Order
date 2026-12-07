import { useEffect, useState } from "react";
import { useAuthenticatedApi } from "../../auth/useAuthenticatedApi";
import { rangeQuery, type AnalyticsRange } from "../../api/analytics";
interface Capture {
    kind: "document" | "interview";
    id: string;
    title: string;
    user: string;
    employee: string | null;
    status: string;
    confirmed_at: string | null;
    turns: number | null;
    created_at: string;
}
interface Page {
    items: Capture[];
    next_cursor: string | null;
    scope: "all" | "own";
}
// the same date format as the rest of the analytics page ("28 Nov, 10:43")
const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
// Chicago style: small words stay lowercase unless first or last. Split on spaces only so "don't" keeps its "t".
const SMALL_WORDS = new Set(["a", "an", "the", "of", "in", "to", "for", "per", "and", "or", "on", "at", "by", "with"]);
export const titleCase = (text: string) => text.split(" ").map((word, index, words) =>
    index > 0 && index < words.length - 1 && SMALL_WORDS.has(word.toLowerCase())
        ? word.toLowerCase()
        : word.charAt(0).toUpperCase() + word.slice(1)).join(" ");
export function CaptureReport({ range }: {
    range: AnalyticsRange;
}) {
    const api = useAuthenticatedApi();
    const query = rangeQuery(range);
    const [cursors, setCursors] = useState<(string | null)[]>([null]);
    const cursor = cursors[cursors.length - 1];
    const [data, setData] = useState<Page | null>(null);
    const everyone = data?.scope === "all";
    const [error, setError] = useState<string | null>(null);
    const [retry, setRetry] = useState(0);
    useEffect(() => {
        let active = true;
        setData(null);
        setError(null);
        api<Page>(`/api/analytics/captures?${query}&limit=25${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`).then(page => { if (active)
            setData(page); }, err => { if (active)
            setError(err instanceof Error ? err.message : String(err)); });
        return () => { active = false; };
    }, [api, query, cursor, retry]);
    return <section className="analytics-capture" aria-label="Knowledge captured">
    <div className="analytics-table-scroll" tabIndex={0} role="region" aria-label="Knowledge captured"><table aria-label="Knowledge captured">
      <thead><tr><th>Item</th><th>Kind</th>{everyone && <th>Contributing Account</th>}<th>Knowledge Subject</th><th>Status</th><th>Answers</th><th>Uploaded or Started</th></tr></thead>
      <tbody>{data?.items.map(row => <tr key={row.kind + row.id}>
        <th scope="row">{row.title}</th><td className="analytics-nowrap">{titleCase(row.kind)}</td>{everyone && <td>{row.user}</td>}
        <td>{row.employee ?? "Not Linked"}</td><td className="analytics-nowrap">{row.confirmed_at ? "Transcript Confirmed" : titleCase(row.status.replaceAll("_", " "))}</td>
        <td>{row.turns ?? "-"}</td><td className="analytics-nowrap">{when(row.created_at)}</td>
      </tr>)}{data && !data.items.length && <tr><td colSpan={everyone ? 7 : 6}>No knowledge captured in this period.</td></tr>}</tbody>
    </table></div>
    {!data && !error && <p role="status">Loading captures…</p>}
    {error && <p role="alert">Could not load captures: {error} <button onClick={() => setRetry(n => n + 1)}>Retry Captures</button></p>}
    {(cursors.length > 1 || data?.next_cursor) && <nav className="analytics-pagination" aria-label="Capture pages"><span>Page {cursors.length}</span><button disabled={!data || cursors.length === 1} onClick={() => setCursors(values => values.slice(0, -1))}>Previous Captures</button>
    <button disabled={data?.next_cursor == null} onClick={() => { if (data?.next_cursor != null)
            setCursors(values => [...values, data.next_cursor]); }}>Next Captures</button></nav>}
  </section>;
}
