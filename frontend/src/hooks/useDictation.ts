import { useLayoutEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";

type Result = { isFinal: boolean; 0: { transcript: string } };
interface Recognition {
  continuous: boolean;
  onresult: ((event: { resultIndex: number; results: ArrayLike<Result> }) => void) | null;
  onend: (() => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type Engine = new () => Recognition;

export function useDictation(setText: Dispatch<SetStateAction<string>>) {
  const browser = window as Window & { SpeechRecognition?: Engine; webkitSpeechRecognition?: Engine };
  const Engine = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
  const [phase, setPhase] = useState<"idle" | "listening" | "stopping">("idle");
  const [message, setMessage] = useState("");
  const current = useRef<Recognition | null>(null);
  const keepListening = useRef(false);
  const restartTimer = useRef<number | undefined>(undefined);
  useLayoutEffect(() => () => {
    keepListening.current = false;
    window.clearTimeout(restartTimer.current);
    const session = current.current;
    current.current = null;
    session?.abort();
  }, []);

  function startSession() {
    if (!Engine || !keepListening.current) return;
    try {
      const session = new Engine();
      current.current = session;
      session.continuous = true;
      let consumed = 0;
      session.onresult = ({ resultIndex, results }) => {
        if (current.current !== session) return;
        for (let i = Math.max(resultIndex, consumed); i < results.length; i++) {
          if (!results[i].isFinal) break;
          consumed = i + 1;
          const phrase = results[i][0].transcript.trim();
          if (phrase) setText(draft => draft + (draft && !/\s$/.test(draft) ? " " : "") + phrase);
        }
      };
      session.onend = () => {
        if (current.current !== session) return;
        current.current = null;
        if (keepListening.current) restartTimer.current = window.setTimeout(startSession, 250);
        else setPhase("idle");
      };
      session.onerror = ({ error }) => {
        if (current.current !== session) return;
        if (error === "no-speech") return; // Chrome follows this with an end event.
        keepListening.current = false;
        session.onend?.();
        setMessage(error === "not-allowed" ? "Allow microphone access in Chrome to dictate." : "Dictation ended (" + error + "). Try again.");
      };
      session.start();
      setPhase("listening");
    } catch {
      keepListening.current = false;
      const session = current.current;
      current.current = null;
      session?.abort();
      setPhase("idle");
      setMessage("Chrome could not complete dictation. Check microphone access.");
    }
  }

  function toggle() {
    if (keepListening.current) {
      keepListening.current = false;
      window.clearTimeout(restartTimer.current);
      if (current.current) {
        setPhase("stopping");
        current.current.stop();
      } else {
        setPhase("idle");
      }
      return;
    }
    setMessage("");
    keepListening.current = true;
    startSession();
  }

  return { toggle, phase, message, supported: !!Engine };
}
