# John Smith's Personal Playbook

**Author:** John Smith, PE, GE — Associate Principal, Geotechnical Engineering, Langan (Los Angeles)
**Date:** September 2026
**Written for:** Raj Patel, Priya Nair, Emily Chen — and whoever else inherits this practice

**SYNTHETIC / FICTIONAL DOCUMENT** — invented for the NJIT Knowledge Factory capstone corpus.

---

## Why this exists

This isn't a lessons-learned memo — that's the other document. This is how *I* actually work: the checklists in my head, the questions I ask before anyone else, the meetings I run a certain way because I've learned what happens when I don't. Raj is taking Pacific Crown, Priya is taking Sundial and Coast Ridge, Emily is building her base across both. Read this like notes left in the margin by someone who read the book first.

---

## How I Think About a New Project

Everything starts with the four questions, in this order, every time:

1. **What is the actual performance requirement?** Not the code minimum, not the EOR's habit — the number the structure and the operations actually need.
2. **What does the ground do, at the scale of the structure?** Not the average of the borings — the range, the worst plausible profile, where the transitions are.
3. **How does it get built, by whom, with what rig, in what sequence?**
4. **What does it cost over the life of the asset, and who owns the risk if I'm wrong?**

**The first hour:** I read whatever geotechnical data already exists, even a neighbor's old report, before I read the RFP — I want to know the site's personality before I know the client's ask. I pull an aerial and topo side by side, and I ask whoever brought me in one question: "What's already worrying you about this site?" There's always something.

**The first week:** Historical research gets ordered — Sanborn maps, decades of aerials, grading permits, rail or port records if relevant. I walk the site if feasible, even for a pursuit. I draft a one-page "anticipated anomalies" memo and call a trusted contractor to sanity-check constructability before I've drawn anything.

**The first month:** I have a targeted, not gridded, boring layout informed by the research and the walk. I have a draft zoning concept, an informal tolerance conversation already had with the EOR, and a program scoped to get the data that would change my mind.

---

## My New-Site Walk Checklist

I do not trust a site until I've stood on it. Here's what I actually do:

- **Walk the perimeter first**, not the interior — edges tell you about fill, cut lines, and old property boundaries.
- **Photograph everything that doesn't match the survey** — an old foundation stub, an uncharted drainage channel, a retaining wall older than the building it holds up, pavement cracking that suggests differential movement.
- **Look for vegetation stress patterns** — a line of unusually green or stressed grass can mean a buried utility or moisture anomaly worth a boring.
- **Look at adjacent properties.** Settlement cracks in a neighboring building, tilted fences, out-of-level curbs tell you more than a borrowed regional geology map.
- **Check for prior grading** — cut and fill lines, old drainage swales that don't match current contours.
- **Ask the driller** what isn't in the log yet: rate changes, odors, unusual colors, refusal depths that don't match the summary.
- **Ask the neighbors.** A longtime employee, a security guard who's worked the block for twenty years — they remember the flood, the fire, the time the parking lot sank. I've gotten more useful history from a parking-lot conversation than from an archived report.
- **Note groundwater seeps, staining, standing water** even in dry season — they tell you the water table's real behavior, not the idealized one.
- **Check rig access** — headroom under power lines, gate widths, turning radius, room for spoils handling.

---

## My Boring Log Review Ritual

I read logs in geographic order across the site, not by boring number — I want the story to unfold the way it would if I walked the site underground.

What makes me uneasy, every time:

- **A layer in one boring absent in an adjacent one, with no geologic explanation.** That's a transition I haven't found the edge of yet.
- **Blow counts or CPT tip resistance that jump within a supposedly uniform layer.** Uniform layers should look boring; if they don't, I want another boring.
- **Groundwater readings that don't match tidal or seasonal expectation.** If a waterfront water table doesn't move with the tide record, I want to know why before trusting either.
- **"Fill" logged without any description of what's in it.** Rubble, ballast, organics, and clean engineered fill are different materials; a one-word entry means either sloppy logging or genuinely heterogeneous material — itself useful information.
- **A boring terminated early "due to refusal" with no follow-up.** Shallow refusal in a supposedly soft profile means something, and I want it chased with an offset boring.
- **Driller's notes and lab results telling two different stories.** I trust the real-time observation over a classification from a possibly disturbed sample.

"Show me the boring log, not the average" is the whole discipline here. Averages hide the worst plausible profile, and that's what governs design.

---

## Foundation Selection Decision Tree

This is the sequence I actually run — a sequence of thresholds and caveats, not a flowchart with boxes.

**Step 1 — Get the tolerance number in writing.** If the EOR gives you a generic code-minimum instead of a structure-specific number, push back before proceeding. Don't select a system against an unverified default.

**Step 2 — Zone the site by load and tolerance.** Draw a preliminary map: where is load concentrated and tolerance tight (transfer structures, roof supports, towers), and where is it distributed and generous (slabs, podiums, parking)? Big venues are rarely one problem.

**Step 3 — For generous-tolerance, distributed-load zones:** ask whether native or improved ground can meet settlement criteria without deep foundations.
- Continuous compressible layer under roughly 40–50 feet over competent material: ground improvement is worth pricing.
- Highly variable layer or known obstructions (rail-era timber, old foundations): price ground improvement with a larger obstruction contingency, or reconsider.
- Owner won't fund real verification (test section, load testing, instrumentation): don't recommend an aggressive design — price the conservative alternative honestly.

**Step 4 — For tight-tolerance, concentrated-load zones:** default to deep foundations unless the ground genuinely won't support them economically. Check driveability and obstruction risk against the historical record; consider drilled displacement or augercast where vibration is a concern.

**Step 5 — Check zone boundaries.** Wherever two systems meet, run an explicit differential settlement compatibility check.

**Step 6 — Check constructability and contractor market depth.** If you can't get three qualified contractors comfortable bidding it, the design isn't ready.

**Step 7 — Price both baseline and optimized alternative**, showing the optimized option's added verification cost explicitly, and let the owner choose with real numbers.

**Caveats that override the sequence:**
- Adjacent occupied, vibration-sensitive facilities can rule out entire technique categories regardless of Steps 3–4 (see Coast Ridge Hall D).
- Collapsible or wetting-sensitive soils (see Sundial Palms) invalidate "moderate compressible layer" logic — collapse needs its own analysis.
- Waterfront/hydraulic fill sites need lateral spread checked before the Step 2 zoning map is finalized.

---

## Scoping an Investigation and Defending the Fee

My rule: **scope to the decision, not to a spacing standard.** I write the scope as decisions needing answers — is ground improvement feasible, what's the lateral spread magnitude, is the fill thick enough to require deep foundations — and size the program to each.

When a client pushes back on fee, I don't argue geology — I ask which decision they'd like me to make without the data. "Skip the extra CPTs and I design the whole 11 acres to the worst case I've found anywhere, which costs more than the data would have." That reframing ends the argument, because it's now their choice with a number attached.

I always defend a phased approach: scoping investigation first, sized to the biggest unknowns cheaply, then a design-phase program for what scoping couldn't resolve. I resist single-phase "do it all now" programs on complex sites — you waste money characterizing zones that don't matter and under-characterize the one that does.

---

## Running a Value Engineering Workshop

**Who must be in the room:** the owner's decision-maker (not staff), the EOR principal, the CM/GC preconstruction lead, and a specialty contractor who can speak to constructability and cost in real time. Invite the owner's rep or peer reviewer too — decisions made without them get re-litigated later.

**Agenda, in sequence:**
1. Restate the performance requirement and tolerance — get explicit agreement in the room before discussing alternatives.
2. Present the baseline design, its cost, schedule, and risk profile, without apology.
3. Present each alternative with its cost, schedule, and the additional investigation/verification cost it requires — never present an alternative's savings without its associated verification cost.
4. Open the floor for objections before I state my own recommendation. I want the EOR's concerns on the table first, in their words.
5. State my recommendation, with the caveats and the verification program attached.
6. Close with a decision, an owner, and a date — no workshop ends with "let's think about it" if I can help it.

**Handling the EOR's objections:** I restate their concern before responding — "So your worry is a distributed system can't hold the tight tolerance on the transfer girders?" Nine times out of ten it's a legitimate concern about one zone, not the whole site — exactly the zoning conversation that resolves it. When Ben Halloran raised concerns about the raker columns at Meridian, the answer was to agree those elements needed deep foundations and zone accordingly; the disagreement dissolved once we split the site by tolerance.

**Closing on a decision:** I never let a workshop end without a named verification program attached to whatever's chosen. If the aggressive option wins, the room agrees, in that meeting, on the test section, instrumentation, and QA burden — not deferred to a later meeting.

---

## How I Write a Report

**Structure:** executive summary first, with the decision stated before the background. Then site description, subsurface conditions (worst plausible profile emphasized, not buried in an appendix), analysis, recommendations, and a clearly labeled limitations section.

**Executive summary contains:** the recommended foundation approach in one paragraph, the key numbers (settlement, capacity, or mitigation performance), the cost and schedule implication in plain language, and what I need from the reader and by when.

**What I refuse to write:** a recommendation I don't believe will hold up, presented as more certain than the data supports. If I'm not confident, the report says so explicitly, with what additional data or verification would increase confidence — I don't hide uncertainty behind qualifying language designed to protect me rather than inform the reader.

**Risk allocation language:** every report states plainly what we're taking responsibility for and what we're not. "A geotechnical report is a risk allocation document that happens to contain soil data," and I write it that way on purpose — the limitations section isn't boilerplate, it's a map of who owns what if reality departs from the prediction.

**Uncertain recommendations:** I say so, with a number attached to the uncertainty where I can — "predicted settlement of 0.5 to 1.2 inches, with the range driven by uncertainty in the compressibility of the upper clay; a test section would narrow this range before construction." I do not present a single number when I don't have single-number confidence.

---

## Bad-News Protocol

**The phone call script:** I call, I state the problem in one sentence, I state the cost and schedule impact with a number (even a preliminary range), and I state what we're doing about it right now. I do not lead with an apology or a long technical explanation — those come after the headline.

**Sequencing:** the client's most senior decision-maker on the project hears it from me first, by phone, before anyone else on either team. Then I loop in our own project team and the client's broader team, generally within the same day. I never let a client learn something went wrong secondhand or in a meeting where they're the last to know.

**Presenting options with numbers:** I never deliver bad news without at least a preliminary path forward — "here's what happened, here's the likely cost range, here are two ways to address it, and here's what I recommend and why." A problem without an accompanying option isn't useful information yet; it's just anxiety.

---

## Client Meeting Playbook

**Preparation:** I know what decision the meeting needs to produce before I walk in, and I know what I'll do if the client pushes back on my recommendation.

**The first ten minutes:** I ask questions, not to fill time but because I genuinely want to know what's changed since the last time we talked, what's worrying them, and whether anything upstream (budget, schedule, ownership) has shifted. I don't offer an opinion in those first ten minutes.

**Never surprise a client in a meeting.** Anything that's going into the meeting as news should have already been a phone call. Meetings are for decisions, not disclosures.

**Ending:** every meeting ends with a list of owners and dates — who is doing what, by when. I say it out loud and I follow up in writing within 24 hours.

---

## Business Development Playbook

**Building a relationship over years:** I treat every project, even a small one, as an audition for the next one. Camino Verde Spring Training Complex was a small, fast project for Pacific Crown, and its real value wasn't the fee — it was the trust that made the much larger Meridian Field pursuit possible.

**Go/no-go filter:** I ask three questions before committing pursuit resources — do we have a genuine technical differentiator for this specific site, is the client relationship real or aspirational, and can we win the fee conversation without compromising the scope needed to do the job right. If the answer to any of these is a clear no, I say no to the pursuit, however attractive the project looks on paper.

**The pursuit team:** I put a senior technical lead, a junior who will do real work on the project (not just watch), and someone from business development or marketing on every serious pursuit team from day one, not added later.

**The interview:** I answer the panel's first question with a question of my own when it's underspecified — "before I answer that, can you tell me what's kept you up at night about this site?" It usually gets me the real question behind the asked one.

**Fee strategy:** I hold fee on technical scope I believe is necessary to do the job responsibly, and I'm willing to lose a pursuit over it rather than sign a scope I know is inadequate. I've walked from two projects over exactly this kind of pressure, and I'd do it again.

**After a loss:** I call the client, thank them for the opportunity, ask what drove the decision, and stay in touch anyway. Some of my best long-term relationships started with a loss I handled well.

---

## How I Mentor

I answer questions with questions — "what's the load? what's the tolerance? what did the CPT say at that location?" I want the reasoning, not the answer, because the answer changes site to site and the reasoning doesn't.

I put juniors in front of clients on purpose, before they feel ready. Emily Chen presented instrumentation data directly to the Meridian owner's panel during the verification phase — that wasn't an accident, that was deliberate.

I let people fail safely — on an internal memo, a draft calculation, a low-stakes recommendation reviewed before it goes out — rather than in front of a client on something that matters. I review work by asking the engineer to walk me through their reasoning before I look at their number; if the reasoning is sound, I trust the number more even before I check it.

---

## My Personal Rules — Non-Negotiables

1. Never let the seal follow the schedule. If I don't believe it, I don't sign it — I've walked away from two projects over this.
2. Tell bad news myself, by phone, with a number, before anyone else hears it.
3. Never present a foundation recommendation without stating the tolerance it was checked against.
4. Every aggressive design gets a named verification program, in writing, before construction starts.
5. Buy the historical record before the first boring is drilled.
6. Never let one worst-case control 100% of a large footprint without checking whether zoning would serve better.
7. Get three contractors comfortable bidding a design before I call it finished.
8. Document dissent in writing when a client overrides my recommendation, then support the team's decision fully.
9. Give the credit away — name the team in front of the client, every time.
10. Never surprise a client in a meeting.
11. Ask "what changed since we last talked?" before offering an opinion in any client meeting.
12. Treat every relationship as a multi-decade asset, not a single-project transaction.

---

## Things I'm Not Good At — Get Help

- **Structural analysis and member sizing.** I read structural drawings well and argue with EORs productively, but I do not size members or sign structural calculations. Get Ben Halloran or another qualified SE.
- **Advanced numerical/constitutive modeling.** I'm a consumer, not a producer, of these models, and I'm skeptical of results not calibrated to site data and a load test. Loop in someone who actually develops these models if the project needs it.
- **Environmental engineering.** I screen for cost drivers — contaminated spoils, dewatering discharge permits — but I am not the person who should scope or sign that work.
- **East Coast, Gulf Coast, and international practice.** My calibration is Southern California, Nevada, Arizona, and the Pacific Northwest. I say so explicitly rather than guess at a regional geology I don't know well.
- **The most recent code cycle details since 2025.** Defer to Dr. Alan Whitfield and the internal seismic group on current ground motion development.
- **Hydrology/flood modeling, pavement design of consequence, rock tunneling.** Not my expertise — bring in the right specialist rather than stretch into it.
- **Detailed cost estimating.** I build quantity-based order-of-magnitude ranges and make a contractor price them. I do not trust my own unit-price assumptions as a final number.

---

## Templates

### Foundation Alternatives Comparison Table (template, with Meridian Field example)

| Criterion | Alternative A — Site-Wide Driven Piles | Alternative B — Zoned Hybrid (GI + Targeted Deep Foundations) |
|---|---|---|
| Foundation package cost | $78.5M | $31.4M |
| Foundation duration | 14 months | ~10 months |
| Predicted total settlement | <1.0 in (uniform assumption) | 0.9 in (measured: 0.7 in) |
| Predicted differential settlement | 1/480 target, less margin | 0.4 in predicted (measured: 0.3 in) |
| Vibration/noise exposure to neighbors | High — driven piles site-wide | Low to moderate — rigid inclusions quieter; piles limited to concentrated-load zones |
| Verification program required | Standard installation records | Instrumented test section, 2 static load tests to 250%, 1 bi-directional test, 46 settlement plates, 12 piezometers, 3% verification testing |
| Additional investigation/verification cost | Included in baseline scope | ~$1.6M incremental |
| Contractor market depth | Constrained by 40-week pile delivery | Deeper market for both rigid inclusion and drilled displacement subcontractors |
| Owner's residual risk | Lower design risk, higher first cost | Higher design sophistication, offset by verification program |

### Geotechnical Risk Register (template, with Sundial Palms example rows)

| Risk # | Risk description | Zone/location | Likelihood | Potential cost impact | Mitigation / verification | Owner of residual risk |
|---|---|---|---|---|---|---|
| R-01 | Collapsible soil wetting-induced settlement under tower loads | Tower footprint | Moderate-High | $2M–$6M if untreated | Deep foundations through collapsible zone under tower; pre-wetting/compaction elsewhere with monitoring | Design-mitigated; residual risk to owner if monitoring thresholds exceeded |
| R-02 | Undocumented deep fill variability beneath podium | Podium footprint | Moderate | $1M–$3M | Targeted CPT program; zone-specific contingency; verification borings during grading | Shared — contractor differing-site-conditions clause applies beyond named contingency |
| R-03 | Tower/podium differential settlement at structural interface | Tower-podium boundary | Moderate | Structural distress, unquantified without boundary check | Explicit boundary settlement-compatibility analysis; joint design review with EOR | Design team, pending EOR joint capacity confirmation |
| R-04 | Obstruction risk from prior grading/import fill of unknown origin | Southern parcel | Low-Moderate | $250K–$1M | Historical grading permit research; obstruction contingency line item | Owner, within named contingency; above that, negotiated |

---

## Closing

If you take one thing from this playbook, take the four questions and ask them in order, every time, even when you think you already know the answer. What's the load, and what's the tolerance? What does the ground actually do? How does it get built, and by whom? What does it cost over the life of the asset, and who owns the risk if you're wrong? Everything else in here — the checklists, the templates, the meeting scripts — is just scaffolding around those four questions. Raj, Priya, Emily: you don't need my permission to do this well. You've been doing it well for years. This is just so you don't have to guess at the parts of my job that never made it into a report.

— John

---

*Corpus note: This document is entirely fictional, produced for the NJIT Fall 2026 Knowledge Factory capstone sponsored by Langan. No real individuals, firms, clients, or projects are depicted; all names, figures, and events are synthetic constructs designed to train and evaluate AI persona systems.*
