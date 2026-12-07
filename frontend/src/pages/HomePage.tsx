import { useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Icon, type IconName } from "../components/ui/Icon";
import type { PageId } from "../routing/routes";
import "../styles/home.css";

const destinations: { id: PageId; label: string; description: string; icon: IconName }[] = [
  { id: "chat", label: "Chat", description: "Ask a question and get answers grounded in Langan's captured expertise.", icon: "chat" },
  { id: "personas", label: "Persona Library", description: "Browse experts and teams, then consult the knowledge they've shared.", icon: "library" },
  { id: "interview", label: "My Knowledge", description: "Capture what you know through a guided interview and supporting documents.", icon: "knowledge" },
  { id: "analytics", label: "Analytics", description: "See how knowledge is being used across conversations and topics.", icon: "chart" },
];

// "How it works" told two ways: for someone new looking for answers, and for an experienced
// engineer whose knowledge is worth keeping.
type Audience = "new" | "experienced";
const audiences: { id: Audience; label: string; hint: string; icon: IconName }[] = [
  { id: "new", label: "I'm new here", hint: "Find answers from the engineers who've done it before.", icon: "person" },
  { id: "experienced", label: "I have knowledge to share", hint: "Record what you know so it outlasts the project.", icon: "knowledge" },
];
const about: Record<Audience, { title: string; intro: string; steps: { title: string; body: string }[] }> = {
  new: {
    title: "Learn from the people who've done it before.",
    intro: "Joining a project means picking up years of context fast. Akasha lets you ask the firm's experienced engineers through personas built from their interviews and documents, whenever you need to, without waiting for a meeting.",
    steps: [
      { title: "Find", body: "Browse the Persona Library for a person or a role, like a geotechnical lead or a remediation project manager, and see what they cover." },
      { title: "Ask", body: "Ask in Chat the way you'd ask a colleague, and follow up as much as you need. No question is too basic." },
      { title: "Check", body: "Every answer cites the interviews and documents it came from, so you can open the source and read the detail yourself." },
    ],
  },
  experienced: {
    title: "Expertise that stays when people move on.",
    intro: "Much of what Langan knows lives in the heads of its most experienced people. Akasha records it while you're here, as a persona anyone can consult, so the next engineer on a project can ask instead of starting from scratch.",
    steps: [
      { title: "Capture", body: "An AI interviewer walks you through the topics for your role, following up wherever an answer is thin. Reports, procedures and other documents you upload add the detail." },
      { title: "Review", body: "Your confirmed interview becomes a persona: a profile of what you know. You review it and decide when it's shared, and with whom." },
      { title: "Pass it on", body: "Colleagues ask your persona in Chat and get answers grounded in your interviews and documents, cited back to the source. Fewer repeat questions for you, and what you know outlasts the project." },
    ],
  },
};

function greeting(hour: number) {
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export function HomePage() {
  const { user } = useAuth();
  const firstName = user?.name?.trim().split(/\s+/)[0];
  // Asked fresh on each visit to the home page; the arrow in the corner asks again.
  const [audience, setAudience] = useState<Audience | null>(null);
  const content = audience && about[audience];
  // after choosing (or starting over) the buttons go away, so keep focus in the block
  const headingRef = useRef<HTMLHeadingElement>(null);
  const chosen = useRef(false);
  useEffect(() => { if (chosen.current) headingRef.current?.focus(); }, [audience]);
  const choose = (next: Audience | null) => { chosen.current = true; setAudience(next); };
  return <main className="home-page">
    <div className="home-content">
      <section className="home-hero">
        <p className="home-eyebrow">Akasha</p>
        <h1>{greeting(new Date().getHours())}{firstName ? `, ${firstName}` : ""}.</h1>
        <p className="home-lede">Find answers from the people who know, or preserve what you know for the people who come next.</p>
        <div className="home-cta">
          <a className="home-primary" href="#/chat">Start a chat <Icon name="arrow" /></a>
          <a className="home-secondary" href="#/interview">Share your knowledge</a>
        </div>
      </section>
      {!content
        ? <section className="home-about home-about--choose" aria-labelledby="home-about-title">
          <div className="home-about-intro home-about-swap">
            <p className="home-eyebrow">How it works</p>
            <h2 id="home-about-title" ref={headingRef} tabIndex={-1}>Which sounds like you?</h2>
            <p>Pick one to see how Akasha works for you.</p>
          </div>
          <div className="home-choices home-about-swap">
            {audiences.map(a => <button key={a.id} type="button" className="home-choice" onClick={() => choose(a.id)}>
              <span className="home-card-icon"><Icon name={a.icon} /></span>
              <strong>{a.label}</strong>
              <span>{a.hint}</span>
              <span className="home-card-go" aria-hidden="true"><Icon name="arrow" /></span>
            </button>)}
          </div>
        </section>
        : <section className="home-about" aria-labelledby="home-about-title">
          <div className="home-about-intro home-about-swap">
            <p className="home-eyebrow">How it works</p>
            <h2 id="home-about-title" ref={headingRef} tabIndex={-1}>{content.title}</h2>
            <p>{content.intro}</p>
          </div>
          <ol className="home-steps home-about-swap">
            {content.steps.map((s, i) => <li key={s.title}>
              <span className="home-step-num" aria-hidden="true">{String(i + 1).padStart(2, "0")}</span>
              <strong>{s.title}</strong>
              <p>{s.body}</p>
            </li>)}
          </ol>
          <button type="button" className="home-about-restart" aria-label="Start over" title="Start over" onClick={() => choose(null)}>
            <Icon name="refresh" />
          </button>
        </section>}
      <nav className="home-grid" aria-label="Workspace destinations">
        {destinations.map(d => <a key={d.id} className="home-card" href={`#/${d.id}`}>
          <span className="home-card-icon"><Icon name={d.icon} /></span>
          <strong>{d.label}</strong>
          <span>{d.description}</span>
          <span className="home-card-go" aria-hidden="true"><Icon name="arrow" /></span>
        </a>)}
      </nav>
    </div>
  </main>;
}
