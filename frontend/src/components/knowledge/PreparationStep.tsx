import { Icon } from "../ui/Icon";
import { navigate } from "../../routing/routes";

export function PreparationStep({ interviewId, finished }: { interviewId?: string; finished: boolean }) {
  const setStep = () => navigate({ id: "interview", step: finished ? "review" : "documents", interviewId });
  return <section className="knowledge-hero">
    <div>
      <h2>Prepare to share your expertise.</h2>
      <p>Use an AI-powered interview to document project experience, key decisions, and lessons learned. Consider the context and practical guidance that would help colleagues apply your knowledge.</p>
      <button className="primary" aria-describedby={finished ? "one-interview-note" : undefined}
        onClick={() => setStep()}>{finished ? "View transcript" : "Begin preparation"} <Icon name="arrow" />
      </button>
      {finished && <p id="one-interview-note" className="small-note">This interview is complete. Review its transcript, or confirm it to start another interview.</p>}
    </div>
    <aside>
      <p className="eyebrow">WHAT TO THINK ABOUT</p>
      <h3>Identify the insights that matter.</h3>
      <ul>
        <li>Projects that shaped your approach</li>
        <li>Decisions and the tradeoffs behind them</li>
        <li>Lessons learned and recommended practices</li>
        <li>Guidance for colleagues and project successors</li>
      </ul>
    </aside>
  </section>;
}
