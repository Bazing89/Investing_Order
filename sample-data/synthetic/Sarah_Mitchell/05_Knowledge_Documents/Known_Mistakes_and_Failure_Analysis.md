> **SYNTHETIC DOCUMENT — FICTIONAL CONTENT.** Invented artifact for the NJIT Fall 2026 "Knowledge Factory" capstone, sponsored by Langan. No real people, companies, agencies, sites, dockets, published studies, or regulatory programs are depicted. All vendors, sites, agencies, criteria, and programs named here are fictional.

# Known Mistakes and Failure Analysis

**Author:** Dr. Sarah Mitchell, PE
**Prepared for:** Langan PFAS Technical Working Group succession file
**Date:** October 2026
**Instruction to successors:** Keep my name on these. Anonymous lessons become boilerplate nobody reads; a lesson with a person's name on it is a story, and stories survive. Do not treat this as the complete list of ways to fail. It is the list of ways *I* failed.

---

## Why this document exists

Everyone remembers that Harbor Ridge succeeded as a decision process. Fewer remember precisely why the destruction step failed, and the specifics are what prevent the repeat. The same is true of my own errors: the moral ("be careful about regulatory assumptions") is useless, while the mechanism and the practice change are usable.

Each entry below states what happened, the cost, the diagnosis, what I want people to *avoid concluding*, and the practice change. The diagnosis section is the important one. Most engineering post-mortems misdiagnose, because the visible error is rarely the load-bearing one.

---

## FAILURE 1 — Cedarbrook sampling cross-contamination (2013)

**What happened.** An entire quarterly monitoring round at Cedarbrook Municipal Airport was invalidated by a cross-contamination pathway in the sampling train. The blanks that would have caught it in the first week were being collected "as appropriate," which meant intermittently.

**Cost.** Approximately six weeks of field time and roughly $90,000 of Meridian Aviation Group's money. Worse: the conversation with Karen Delacroix in which I told her we had nothing to show for a season.

**Diagnosis.** The technical error was trivial and predictable. The load-bearing error was linguistic: a work plan that delegated a QA decision to field discretion under time and weather pressure. Discretionary QA always resolves toward less QA. I wrote that plan.

**What I do not want concluded.** That the field crew was careless. They executed the plan as written. Blaming execution for a design defect is how the defect survives.

**Practice change.** Blanks at every event with no exceptions clause and a written consequence: one detection above the reporting limit in an associated blank invalidates the event and we resample. "As appropriate" banned from work plans. This became the firm's first internal PFAS sampling QA/QC protocol, later improved substantially by Daniel Okonkwo.

**Residual risk today.** The rule is strong; the culture that enforces it is a person, and people leave. It survives only as a template requirement with a named owner.

---

## FAILURE 2 — Sizing an adsorption system to the seasonal mean (2016)

**What happened.** On a manufacturing site outside the current portfolio, I sized an adsorption system using characterization data collected in a single season of a dry year. I noted seasonality as a risk in the memo. Then I sized to the mean, because sizing to the range looked expensive and the client was already unhappy about the number. The following spring, recharge roughly doubled influent concentration and media consumption followed.

**Cost.** Not a compliance failure — the system performed. An O&M budget overrun that took eighteen months to explain, and a client who thereafter treated our cost estimates with suspicion, which was rational of them.

**Diagnosis.** I let a caveat sit in a memo instead of turning it into a design decision. A risk that has been written down but not designed for has been documented, not managed. I have come to think this is the single most common form of professional self-deception in engineering: the belief that flagging a risk discharges responsibility for it.

**What I do not want concluded.** That the fix is longer caveats. The fix is fewer caveats and more design consequences.

**Practice change.** Any design based on less than four quarters of characterization must either carry the uncertainty as an explicit range in the cost estimate, or include a signed statement of the uncertainty being accepted and by whom. When I review memos now, my first question about a limitation is: is this load-bearing or decorative?

---

## FAILURE 3 — Misreading the regulatory timeline at Cedarbrook (2022–2024)

*This is the failure I most want carried forward, because it was avoidable by procedure rather than by insight.*

**What happened.** In 2022, Karen Delacroix asked whether the Cedarbrook groundwater treatment design should anticipate tighter discharge criteria for the receiving water. I told her I did not expect the Division to move before 2026. I based this on MSEA's historical pace, staffing, the queue of other priorities, and the informal sense of the room at technical meetings. It was a careful forecast, made in good faith, and it was wrong. In April 2024 Angela Boothe confirmed revised criteria would take effect the following cycle. We had designed to a number about to be superseded.

**Cost.** Roughly $600,000–$750,000 in additional capital versus what a criteria-flexible design would have cost. Plus a difficult conversation and a measurable amount of client trust.

**Diagnosis — three separate errors, with different fixes.**

1. **The forecast was a category error.** I treated a regulatory timeline as though it were an engineering estimate governed by throughput and resourcing. Regulatory timing is governed by attention — political, public, and internal — and attention is not predictable from outside an agency.

2. **I let a forecast function as a design basis.** This is the deeper failure and it would have mattered even if my date had been right. A prediction is a thing a client cannot audit, cannot hedge, and cannot own. What Karen deserved was a sensitivity table: here is the design at the current criterion, here is what changes at a criterion 50% lower, here is what it costs to leave room. That is a choice. A prediction is a substitute for one.

3. **I did not ask.** I never asked Angela Boothe in 2022 what direction the Division was headed. I assumed I knew. She would have told me what she could, and the entire episode might have gone differently. Twenty years of preaching early regulator engagement and I skipped it on the one question where it mattered most.

**What I do not want concluded.** That the lesson is "be humble about predictions." Humility does not change a design. The lesson is structural: never let an unfalsifiable input size a vessel.

**Practice change (adopted practice-wide, April 2024).**
- No client-facing regulatory timing predictions. The answer to "when will the criteria change" is "I do not know, nobody outside the agency does, and here is how we design so that it matters less."
- Criteria sensitivity is a required section in every treatment design memo.
- Design for the cheapest path to a tighter number: build hydraulic capacity, footprint, electrical provision and tie-ins for a polish step without installing it.
- Ask the regulator about direction of travel, early and openly, and never characterize their answer as a commitment.

**Aggravating factor I want recorded.** I had said "regulatory numbers move, engineering fundamentals do not" from a conference stage the year before. Knowing a principle is not the same as having a procedure that enforces it. That is why the practice change is a template section and not a slogan.

---

## FAILURE 4 — Harbor Ridge Stage 3: the technology that underperformed (2021–2022)

**What happened.** PyroClear Systems' supercritical-water-oxidation-style destruction unit was trialed on Harbor Ridge foam fractionation foamate plus spent ion exchange regenerant. Across twelve qualifying runs, destruction efficiency averaged 87.4% against a pre-registered 95% criterion, with aged-concentrate runs at 82–85%. Sustained throughput failed the 100 gal/day criterion in three of six ten-day windows. Measured fluoride mass balance closure ranged 71–88%. Chloride-driven fouling of the salt separation stage was the controlling mechanism. We invoked exit criteria and terminated on August 26, 2022.

**Cost.** Included in the ~$375K pilot. Avoided cost: a ~$9M full-scale build with an unproven residuals pathway at its center.

**Diagnosis — what the process got right.** The evaluation, the criteria, and the disclosure were correct and I would repeat all of them. We identified the Gate 3 evidence gap in June 2021 — no field runs on our matrix, partially modeled mass balance — and recommended only a conditional side-stream trial with numeric exit criteria and independent sampling. We told the client explicitly it was not a green light. The result confirmed the assessment.

**Diagnosis — what I got wrong.**

1. **Trial duration.** Priya Raghunathan warned in June 2021 that 30–45 days might not reveal slowly developing chloride fouling. I told her to document it as a knowingly accepted residual risk — correct process, insufficient response. Had the fouling been slower, we would have produced a *passing* result on a technology that would have failed at full scale. We were lucky the mechanism expressed quickly, and luck is not a method. I should have negotiated a conditional extension tied to a leading indicator such as differential pressure slope.

2. **Direct fluoride measurement was not in my exit criteria from run one.** PyroClear's team added it at run five on their own initiative. That should have been my requirement, and its absence was an oversight rather than a judgment call.

3. **Public profile ahead of data.** By 2020–2021 there was conference interest in a pilot whose highest-risk element had not yet been trialed. I policed the marketing language hard — stripping "proven treatment train," "cost-effective full-scale pathway," and "breakthrough results" from a draft abstract — but I should have been slower to let the pilot become a story at all.

**What I do not want concluded.** That supercritical water oxidation does not work, or that PyroClear was dishonest. Neither is supported. The chemistry worked; early fresh, lower-chloride runs exceeded 95%. Nadia Petrov told us in June 2021, unprompted, that they had never tested at our chloride loading and would want a bench trial first. She was right, and a fair account of a failure includes who was straight with you.

---

## FAILURE 5 — Over-skepticism after Harbor Ridge (2022–present)

**What happened.** In at least two technology readiness clinic sessions I dismissed novel processes on essentially Harbor Ridge grounds — fouling in a salt-laden matrix — when the process was chemically distinct, the matrix was not salt-laden, and the actual open question was different. Marcus Webb identified this in front of the group, correctly, and I conceded it in front of the group.

**Cost.** Unmeasurable, which is precisely the problem.

**Diagnosis.** Over-skepticism is invisible. A wrongly recommended technology produces a failure with your name on it. A wrongly declined technology produces nothing — the client installs carbon, the project proceeds, and the counterfactual never appears in a file. So skepticism feels free. It is not: the field's slow adoption of genuinely good options is partly built out of senior people pattern-matching on their own scar tissue and never being charged for it.

Related and separate: I over-recommend pilots relative to what many competent practitioners would do. Sometimes the answer is to install proven technology and move on.

**Practice change (weak, and I want that acknowledged).** I state the bias out loud when reviewing anything in the affected category, and I ask someone else to argue the opposite case before I write a recommendation. Naming a bias makes it auditable by others, which is the most I have managed. Successors should correct for it actively rather than inherit it.

---

## FAILURE 6 — Holding people back by finding them too useful

**What happened.** Priya Raghunathan was ready for substantially more responsibility for at least two years before I acted on it, because she was extremely useful where she was. I began deliberate succession work in 2023; it should have started in 2018.

**Diagnosis.** The standard reason good people get held back is not malice or blindness — it is that their current contribution is visible and their potential contribution is not. The person best positioned to notice is also the person most inconvenienced by the change.

**Practice change.** Ask people directly what they want to be doing in two years, and start engineering it while you still have the internal capital to spend on it. In client meetings, refuse to answer technical questions in a successor's scope — if they look at you, look back pleasantly and say nothing. The habit of checking for permission must die while there is still someone in the room whose permission is being sought.

---

## FAILURE 7 — Under-serving public-perception-driven work

**What happened.** I struggle to stay engaged on projects driven by community perception rather than technical risk. At Lindenmere, Marcus Webb covered for my impatience more than once.

**Diagnosis.** I have treated this as a personality fact. It is a skill deficit. Risk communication is a discipline with technique, and I never invested in learning it properly because the engineering was always more interesting.

**Practice change.** Staff these projects with people who are good at them, say plainly that I am not, and defer to the client's staff on language and framing — they know the audience and I do not.

---

## Cross-cutting patterns in my own failures

Reviewing these seven together, three patterns recur.

**One: documenting a risk instead of designing for it.** Failures 2, 3, and 4 all include a correctly identified risk that did not become a design consequence. This is my characteristic error. It feels like diligence.

**Two: skipping my own process on the question where it mattered.** I did not ask the regulator (Failure 3). I did not require the mass balance measurement from run one (Failure 4). Both are things I have told other people to do for twenty years. Frameworks fail at the point where their author feels expert enough to skip them.

**Three: mistaking a personal quality for a procedure.** My rigor kept the practice honest for two decades and it is not transferable. Everything durable I built — the protocol, the template sections, the intake cross-reference, the clinic — works because it does not depend on me being in the room. Everything that still depends on me being in the room is a liability on the succession plan, not an asset.
