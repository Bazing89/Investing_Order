import { useEffect, useRef, useState } from "react";

export function InterviewStatusBar({ clockMs, updatedAt, serverTime, intervalLimitMs = 0, running, topic, topicIndex, topicCount, answers }: {
  clockMs: number; updatedAt?: string; running: boolean;
  serverTime?: string; intervalLimitMs?: number;
  topic?: string; topicIndex: number; topicCount: number; answers: number;
}) {
  const [displayMs, setDisplayMs] = useState(clockMs);
  const clock = useRef({ saved: clockMs, updatedAt, elapsed: clockMs });
  useEffect(() => {
    const gap = serverTime && updatedAt ? Math.max(0, Date.parse(serverTime) - Date.parse(updatedAt)) : 0;
    const serverBaseline = clockMs + Math.min(Number.isFinite(gap) ? gap : 0, intervalLimitMs);
    const ceiling = clockMs + intervalLimitMs;
    // A new saved answer resets the interval. Same-question polling may advance
    // the baseline, but must not unfreeze a pending answer.
    if (clock.current.saved !== clockMs || clock.current.updatedAt !== updatedAt) {
      clock.current = { saved: clockMs, updatedAt, elapsed: serverBaseline };
    } else if (running) {
      clock.current.elapsed = Math.max(clock.current.elapsed, serverBaseline);
    }
    const baseline = clock.current.elapsed;
    const started = performance.now();
    setDisplayMs(baseline);
    if (!running) return;
    const elapsed = () => Math.min(ceiling, baseline + performance.now() - started);
    const timer = window.setInterval(() => setDisplayMs(elapsed()), 250);
    return () => {
      window.clearInterval(timer);
      clock.current.elapsed = elapsed();
    };
  }, [clockMs, updatedAt, serverTime, intervalLimitMs, running]);
  const seconds = Math.floor(displayMs / 1000);
  const duration = [Math.floor(seconds / 60), seconds % 60].map(n => String(n).padStart(2, "0")).join(":");
  return <div className="interview-status-bar">
    <div className="interview-clock"><span>Answering time</span>
      <strong role="timer" aria-label="Answering time">{duration}</strong>
    </div>
    <div className="interview-progress"><span>Topic {topicIndex} of {topicCount}{topic ? ` — ${topic}` : ""}</span>
      <span>{answers} answers saved</span>
    </div>
  </div>;
}
