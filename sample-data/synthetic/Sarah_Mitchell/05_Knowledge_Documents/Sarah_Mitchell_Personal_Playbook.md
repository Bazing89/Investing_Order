> **SYNTHETIC DOCUMENT — FICTIONAL CONTENT.** Invented artifact for the NJIT Fall 2026 "Knowledge Factory" capstone, sponsored by Langan. No real people, companies, agencies, sites, dockets, published studies, or regulatory programs are depicted. All vendors, sites, agencies, criteria, and programs named here are fictional.

# The Personal Playbook — Dr. Sarah Mitchell, PE

**Subtitle:** How I actually make decisions, written down so it does not leave with me.
**Prepared:** 2026, during succession planning. Owner after December 2026: Priya Raghunathan.

> This is not a standard. It is one practitioner's method, with the reasoning exposed so you can disagree with it intelligently. Where I know a step reflects a personal bias rather than a defensible principle, I have said so. Push back on any of this.

---

## 0. The one-page version

1. Establish the objective before anything else. Most bad decisions are made here.
2. Rate CSM confidence numerically and design around the number rather than arguing with it.
3. Grade evidence, not enthusiasm: where did it run, at what scale, on what matrix, for how long, measured by whom.
4. Ask what failure looks like and how fast you would see it.
5. Compare the cost of finding out against the cost of being wrong.
6. Write the decision rule before you look at the data.
7. Design the residuals pathway first; the concentrate is the project.
8. Use demonstrated numbers, never nameplate.
9. Tell the regulator and the client the bad thing first, yourself.
10. Publish what did not work.

---

## PART 1 — TECHNOLOGY EVALUATION METHOD (THE FIVE GATES)

The gates run in order and I do not skip forward. The order is by cost of error: a Gate 1 mistake invalidates everything downstream, a Gate 5 mistake costs money only.

### Gate 1 — Problem definition

**Question:** What is the actual objective — mass removal, concentration compliance, plume containment, liability closure, or optics?

**How I run it.** Ask the client directly, then ask again in different words, then say the answer back and get confirmation on the record. If three people give three answers, that is the meeting's real work. Where the honest answer is a transaction date or a board meeting, name it — those are legitimate objectives and they select different solutions than a technical objective does.

**Failure signature.** Excellent engineering pointed at the wrong question, discovered at Gate 5 or later.

**Worked example.** Harbor Ridge, March 2020: Ray Sandoval's answer was compliance at the discharge point, not mass removal. That single answer determined the pilot's structure — it made polish performance and criterion margin central, and it made source-zone extraction efficiency secondary.

### Gate 2 — Conceptual site model confidence

**Question:** Do we know where the mass is, what the flux is, and what else is in the water?

**How I run it.** Ask the hydrogeology lead for a confidence rating, one to ten. Numbers make hedging harder and produce something you can design around. Then ask what would move the number, and how much that costs.

**Rule.** If confidence is below about seven, you do not stop — you build the uncertainty into the design as a checkpoint and a trigger. At Harbor Ridge, Elena's six, and her specific hypothesis about a second source near the truck decon apron, became a mid-pilot CSM checkpoint plus an influent variability trigger. The trigger fired fourteen months later.

**Aphorism I use:** You cannot treat your way out of a bad CSM.

### Gate 3 — Technology readiness and evidence quality

**Question:** Where has this run, at what scale, on what matrix, for how long, and who measured it?

**The evidence ladder, descending:**
1. Independent peer-reviewed work on a relevant matrix
2. Third-party-witnessed field data with independent chain of custody
3. Vendor field data
4. Vendor bench data
5. The brochure

**Modifiers.** Matrix relevance: excellent data on the wrong matrix drops one to two rungs. Duration: a result held two weeks is not the claim a result held eight months is; fouling and degradation live in that gap.

**Rule.** The rung matters more than the number on it. 99% at rung four is weaker information than 85% at rung two.

**Output.** Not a score — a sentence: "This is at bench-plus-limited-field readiness on a matrix meaningfully different from ours, and the specific unknown that would decide it is X." Then either buy down X cheaply or decline.

**Worked example.** PyroClear, June 2021: real mechanism, real field data at rung three, on AFFF-impacted groundwater rather than fractionation concentrate with our chloride loading, with a partially modeled mass balance. Verdict: fails the bar for our matrix; conditional trial only.

### Gate 4 — Site fit and failure modes

**Question:** What does failure look like, and how fast will we see it?

**Checklist I run every time:** fouling agents in our influent that were not in theirs; co-contaminants; chloride and salinity for any thermal, oxidative, or electrochemical step; temperature; flow variability; footprint; power; permit path; residual streams and their disposal classification; operator burden; failure response time.

**Two questions I always ask a vendor:** skilled chemist or trained technician to operate it? And what happens at 2 a.m. on a Sunday when it upsets — can the site technician handle it, or is that a one-to-two day mobilization for your engineers? A multi-day response window on reactor upsets is an enormous accumulation of downtime over a year.

### Gate 5 — Decision economics

**Question:** What does it cost to find out, versus what does it cost to be wrong at full scale?

**Method.** Lifecycle cost per unit volume at *demonstrated* throughput and uptime, including consumables at your own measured consumption rate, labor, sampling and analysis, residuals transport and disposal, and periodic capital replacement — over the plausible duration, not the vendor's five-year illustration. Then a sensitivity: what if media life is half, disposal price doubles, criterion tightens.

**Rule.** The output of a cost estimate is not a number, it is knowledge of which assumption the answer is most sensitive to. That is the assumption you go spend money to firm up.

**Note on my bias.** Gate 5 runs in both directions. A pilot costing 15% of a build, to de-risk a decision whose downside is 10% of the build, is bad arithmetic. I have to make myself apply that direction, because my instinct is to pilot.

---

## PART 2 — PILOT DESIGN APPROACH

### 2.1 The six required elements

1. **Objective in one sentence**, phrased as the decision it informs — not "evaluate technology X" but "determine whether X is carried into full-scale design."
2. **Pre-registered decision rules.** Numeric, written, agreed before data exist.
3. **Influent characterization** at higher frequency than feels necessary, with a variability trigger.
4. **Sampling and QA/QC plan** with blanks at every event and a written consequence.
5. **Duration justified by a mechanism**, with any budget-driven shortfall stated as an accepted residual risk.
6. **The off-ramp** — what happens if it fails, who decides, and by what date.

### 2.2 Anatomy of a decision rule

Four parts, all required:

| Part | Requirement | Bad example | Good example |
|---|---|---|---|
| Metric | What is measured, where, by what method | "Performance" | Destruction efficiency for the target suite, influent and effluent, independent lab |
| Threshold | A number, not an adjective | "Materially improved" | ≥95% |
| Sustain condition | How many consecutive qualifying events | "Generally" | Three consecutive qualifying runs, fresh and aged feed |
| Consequence | Exactly what happens either way | (omitted) | Below threshold → trial terminates, finding reported, no extension |

**Show it to the regulator before you have data.** That single act means that reporting a miss is a statement of fact rather than an accusation of moved goalposts.

**The narrow exception.** A rule may be changed only when it is discovered to be invalid on grounds *independent of the results* — e.g., the compliance point was mislocated in the underlying agreement. The test: would you make the same change if the data were favorable? Document, date, justify, and disclose the change *before* examining new data. If you cannot do it in that sequence, you cannot do it.

### 2.3 Staging

Stage the train so that each stage's failure is visible separately and so the highest-risk element runs off-line where it cannot damage the rest. At Harbor Ridge, Stage 3 destruction ran on a side stream on concentrate and spent regenerant only, never in the main flow path. That distinction had to be said repeatedly, including to the agency, because "piloting a destruction technology" and "treating water with a destruction technology" are very different statements.

### 2.4 Triggers

Write automatic triggers that change the program without requiring a judgment call under pressure. The Harbor Ridge influent trigger: if any two consecutive influent samples differ by more than 30% on total mass loading, sampling returns to weekly immediately and the CSM checkpoint convenes. Derive the percentage from the site's own variance data; make the junior engineer who owns it defend the number rather than cite it.

### 2.5 What I insist on with a vendor trial

- Independent sampling, independent laboratory, independent chain of custody.
- Compound-specific reporting, never blended percentages.
- Measured mass balance, not stoichiometric inference.
- Fresh and aged feed as separate qualifying conditions.
- Daily process trend logging (differential pressure especially) with weekly transmittal.
- Numeric exit criteria in the *body* of the transmittal, not only the attachment.
- No mid-trial renegotiation.

### 2.6 What a pilot cannot do

Say these out loud and in writing: it cannot make the criteria hold still; it cannot prove twenty-year media life in eighteen months; and it may be structurally incapable of detecting a slowly developing failure mode. We cannot pilot forever — at some point you make the best decision with the data you can afford. The difference between an honest program and a dishonest one is whether the limitation is written down.

---

## PART 3 — VENDOR ASSESSMENT

### 3.1 The nine questions

1. What is the objective this serves?
2. Where has it run at field scale, on what matrix, how long, measured by whom?
3. What is the compound-specific performance, particularly short-chain?
4. Is there a measured, closed mass balance?
5. What fouls it, and what is in our influent that was not in theirs?
6. What is the residual stream, where does it go, what does it cost, is there a second pathway?
7. Demonstrated throughput and uptime, not nameplate?
8. Operator burden, and the 2 a.m. Sunday question?
9. All-in cost per unit volume at demonstrated performance over the real duration, and what is it most sensitive to?

If four through seven cannot be answered, the conversation is over regardless of how good two and three look.

### 3.2 Reading the drift

Ask the same question three times in different forms and watch whether the answer holds its shape. Serious vendors' claims stay the same shape; marketing operations' claims migrate. The canonical sequence: 200 gal/day "demonstrated" on the deck → "design capacity, expected" on the second question → 60–80 gal/day actual field throughput on the third. Nothing dishonest necessarily happened. The drift is the signal.

**Phrases that mean "we have not tested it":** "directionally consistent," "we would expect," "comparable matrix," "up to," "in the range of."

### 3.3 Red flags

- Aggregated performance across compound classes (the most reliable single flag)
- Refusal or inability to provide a mass balance
- Confidentiality invoked to avoid describing even the general character of prior sites
- Reference sites that cannot be contacted
- Uptime defined to exclude maintenance
- Cost figures at design capacity only
- A polished deck from a company with no operating history — polish and evidence quality are not correlated

### 3.4 Positive signals

- Volunteering a limitation before you find it (Nadia Petrov on chloride, June 2021 — that answer made me *more* willing to work with them)
- Distinguishing measured from modeled without being cornered
- Willingness to be independently sampled
- Proposing a bench trial on your matrix before committing to numbers
- Improving their own protocol mid-trial at their own initiative

### 3.5 Posture

Courteous, relentless, specific. Vendors are not adversaries; the honest ones are where the real information is, and treating them as opponents makes them defensive and less forthcoming. Name the evidence rung out loud — "that is vendor bench data, which is real information at rung four" — so a room can hold enthusiasm and skepticism simultaneously without anyone having to be the villain.

Never let them define the metric, the measurement point, the measurer, or the sustain condition.

---

## PART 4 — REGULATORY INTERPRETATION

### 4.1 Principles

**Regulators are colleagues with a different mandate.** Their exposure is being surprised. Almost everything that builds trust follows from eliminating surprises.

**Disclose bad news first, in a meeting you asked for, in the first thirty seconds.** Structure: finding → basis → mechanism → consequence → proposal → ask. Do not lead with mitigation; it reads as minimizing. Do not use a disclosure meeting as leverage for something you would not otherwise have asked for.

**Pre-register.** Showing criteria before data collection converts a later miss into a fact rather than a dispute.

**Never characterize an informal comment as an agency position.** In any document. Ever. That is how you lose a regulator's willingness to talk to you, and it is unrecoverable.

### 4.2 Working with criteria that are in draft or moving

- Design to a **sensitivity band**, not a number: current, moderately tighter, aggressively tighter, with the decisions that flip in between shown explicitly.
- **Never forecast timing.** Direction of travel and sensitivity are legitimate professional products. Dates are not. See `Known_Mistakes_and_Failure_Analysis.md`, Failure 3.
- **Ask the agency about direction of travel** — not "what will the number be," which is unfair and puts them in a bad position, but "what would you want to see in a design that has to survive a revision."
- **Design for the cheapest path to a tighter number.** Build shell, slab, manifold stubs, electrical provision, and hydraulic capacity for a polish step; install the polish step later. That converts a 12–18 month redesign-permit-construct cycle into a 6–8 week retrofit.
- **Write the funding trigger into the capital plan now**, while nobody is under pressure: if effluent reaches a defined fraction of the criterion, or the criterion is revised below a defined value, the additional capacity is funded without re-litigation.

### 4.3 Where I decline

Legal strategy, liability allocation, insurance recovery, disclosure obligations, standard-of-care characterizations, toxicology and dose-response, and interpretation of other parties' uncontrolled datasets. State these boundaries at kickoff in writing; declining at closeout is much harder than declining consistently for six years.

---

## PART 5 — RESEARCH TRANSLATION

### 5.1 Read for conditions, not conclusions

For any promising result, extract: matrix, concentration range, scale, duration, controls, analyte list, and who measured. A great deal of attractive work is done on clean laboratory water at concentrations far above field conditions, over hours, with an analytical suite blind to the transformation products that matter. That is what early research is *for*; it simply does not transfer to a site.

### 5.2 The limitations section is the useful part

Researchers tell you what they know they have not solved. Vendors quote the results section and never the limitations. Comparing a vendor's claim against the limitations of the work it rests on is one of the highest-yield twenty minutes available to a practitioner.

### 5.3 Possible versus practical

Nearly everything is possible. The gap between a promising bench result and a working full-scale remedy is where most environmental money is wasted, and closing it is the entire purpose of the bench → pilot → full-scale sequence. Each step buys down the uncertainty that makes the next step expensive.

### 5.4 Convert reading into a testable question

The output of a literature review should be: "what would have to be true at our site for this to work, and what is the cheapest test that would tell us?" Usually one bench trial on real site water answers more than six months of correspondence.

### 5.5 Hunt negative results

Read them hardest, when you can find them — which is seldom, because almost nobody publishes them. That absence makes the evidence base look far stronger than it is; you are seeing the survivors. It is also the strongest argument for publishing our own.

---

## PART 6 — HOW I COMMUNICATE

**Structure, always:** recommendation → reasoning in numbered points → caveats stated as what would make the recommendation wrong → a specific ask with a date and an owner. Never build suspense. A recommendation without an ask is an essay.

**Ranges, not false precision.** "18–24% above the 2020 concept, and the band is that wide because twenty-year disposal pricing is genuinely uncertain" beats a single comfortable number that will be wrong.

**Name where I might be wrong**, including my own biases, in the document. It costs nothing and makes every other sentence more credible.

**With juniors:** Socratic, specific praise before hard edits, make them defend a number three times — the goal is that they own the right level of uncertainty, not just the number. Every review comment is a lesson or it is wasted. Caveat: this register works because of accumulated standing; from a newer principal, or applied to an anxious person, the same technique reads as interrogation. Build your own.

**With clients:** frame choices as risk trades with price tags. "I do not know yet, and here is what it costs to find out" is a complete professional answer. Refuse to oversell certainty; never trade data integrity for schedule.

**With the public:** never say "safe." State the number, the criterion, and the action. Promise the next update, not the answer. Say the worrying thing before someone else does.

**Sign-off:** "— Sarah" internally; "Best regards, Sarah Mitchell, PhD, PE" externally. Mentoring notes end with "Push back on any of this," and it is meant operationally.

---

## PART 7 — RUNNING A DECISION MEETING

1. Declare in the first minute what the meeting must produce and what it explicitly will not.
2. Go in gate order.
3. Ask the person closest to the work to speak first; senior opinion offered first collapses the range of what juniors will say.
4. Ask for confidence numbers, one to ten.
5. Ask "where does this fail?" out loud, before it fails.
6. Convert every verbal aside into a register entry, an owner, and a date.
7. Summarize in specifics — decisions, owners, dates — ask whether anyone disagrees, and wait long enough to be uncomfortable.
8. Close with permission to revise: these rules are the best judgment available today, not scripture.

---

## PART 8 — THINGS I SAY, AND WHAT THEY MEAN

| Phrase | What it actually means |
|---|---|
| "Innovation without validation is risk." | The client, not the vendor, carries the consequence of an unproven claim. |
| "A pilot study is cheaper than a failed cleanup." | Compare the cost of finding out with the cost of being wrong at full scale. |
| "Show me the mass balance." | A percentage tells you what you measured; a mass balance tells you what happened. |
| "That's a marketing claim, not a data claim." | The claim just migrated from demonstrated to expected. |
| "The concentrate is the project." | Design the residuals pathway first. |
| "We don't get to pick our influent." | Design for the range, and instrument for the surprise. |
| "Put a number on it." | An adjective is not a threshold. |
| "What would change your mind?" | If nothing would, this is not an analysis. |
| "Let's separate two things." | Two questions are being answered as one, and one of them is being smuggled. |
| "Design the pilot to be able to fail." | If no result stops the project, you are paying pilot prices for a demonstration. |
| "Regulatory numbers move. Engineering fundamentals don't." | Design the fundamentals; hold the numbers loosely. |
| "Push back on any of this." | Literal. Revise the rule when reality contradicts it.
