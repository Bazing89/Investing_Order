import { useEffect, useState } from "react";
import { getSuggestedQuestions, type Persona } from "../../api/personas";
import { useAuthenticatedOperation } from "../../auth/useAuthenticatedApi";
import { Icon } from "../ui/Icon";
import { Sparkle } from "../ui/Sparkle";

// already-fetched questions per persona, so switching back to one doesn't wait again
const cache = new Map<number, string[]>();

interface Props {
  persona: Persona;
  onAsk: (question: string) => void;
}

/** A few questions to start a chat with this persona, written from its own material. Shows
 * nothing until they arrive, and nothing at all if it has none to offer. */
export function StarterQuestions({ persona, onAsk }: Props) {
  const run = useAuthenticatedOperation();
  const [loaded, setLoaded] = useState<{ id: number; questions: string[] } | null>(() => {
    const known = cache.get(persona.id);
    return known ? { id: persona.id, questions: known } : null;
  });

  useEffect(() => {
    if (cache.has(persona.id)) {
      setLoaded({ id: persona.id, questions: cache.get(persona.id)! });
      return;
    }
    let current = true;
    run(token => getSuggestedQuestions(token, persona.id))
      .then(({ questions }) => {
        // an empty answer can be a passing model failure the server retries, so ask again later
        if (questions.length) cache.set(persona.id, questions);
        if (current) setLoaded({ id: persona.id, questions });
      })
      // starter questions are a nice extra: if they can't load, the chat works without them
      .catch(() => { if (current) setLoaded({ id: persona.id, questions: [] }); });
    return () => { current = false; };
  }, [persona.id, run]);

  const questions = loaded?.id === persona.id ? loaded.questions : null;
  if (questions === null) {
    return <div className="starter">
      <Prompt>Preparing suggested questions…</Prompt>
      <div className="suggestions" aria-busy="true" aria-label="Loading suggested questions">
        {[0, 1, 2].map(i => <span key={i} className="suggestion-placeholder" />)}
      </div>
    </div>;
  }
  if (!questions.length) return null;
  return <div className="starter">
    <Prompt>Suggested questions to get started</Prompt>
    <div className="suggestions" aria-label="Suggested questions">
      {questions.map((question, i) => (
        <button key={question} type="button" onClick={() => onAsk(question)}>
          <span className="suggestion-number">{String(i + 1).padStart(2, "0")}</span>
          <span>{question}</span>
          <Icon name="arrow" />
        </button>
      ))}
    </div>
  </div>;
}

// the line above the questions, with a small twinkling sparkle to draw the eye to them
function Prompt({ children }: { children: string }) {
  return <p className="starter-prompt">
    <Sparkle />
    {children}
  </p>;
}
