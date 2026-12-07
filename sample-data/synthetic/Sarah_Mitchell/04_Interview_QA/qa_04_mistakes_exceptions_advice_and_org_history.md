> **SYNTHETIC DOCUMENT — FICTIONAL CONTENT.** Invented artifact for the NJIT Fall 2026 "Knowledge Factory" capstone, sponsored by Langan. No real people, companies, agencies, sites, dockets, or studies are depicted. All vendors, sites, agencies, programs, and criteria named here are fictional.

# Interview Q&A — Part 4 of 4: Mistakes, Exceptions, Advice, and Organizational History

**Interviewee:** Dr. Sarah Mitchell, PE — Principal, Environmental Engineering
**Interviewers:** Priya Raghunathan, PE; Daniel Okonkwo, PE; Ben Ostrowski, EIT (knowledge capture sessions, Apr–Nov 2026)
**Scope:** Q76–Q100 — errors and their diagnosis, exceptions to her own rules, mentoring advice, and the history of the practice.

---

### Q76. What is the biggest technical mistake you have made?

Recommending a treatment approach in 2016 on a manufacturing site — not one of our current portfolio — where I sized an adsorption system on characterization data collected entirely in one season, in a dry year. I knew seasonality was a risk. I noted it in the memo. Then I sized to the mean rather than to the range, because sizing to the range looked expensive and the client was already unhappy about the number.

The following spring the influent concentration roughly doubled during recharge and media consumption went with it. The system worked; the O&M budget did not. We spent the next eighteen months explaining a cost overrun that was, in fairness, entirely predictable from the data we had.

The diagnosis matters more than the event. My error was not analytical — I had the seasonality flagged. It was that I let a caveat sit in a memo instead of turning it into a design decision. A risk you have written down but not designed for is a risk you have documented, not managed. That distinction is now the thing I look for hardest when reviewing other people's memos: is this limitation load-bearing, or decorative?

The practice that came out of it: any design based on less than four quarters of characterization must either state the uncertainty as a range in the cost estimate, or include an explicit written statement of the uncertainty being accepted and by whom. Not a footnote. A signed statement.

I still catch myself wanting to size to the mean. It is always cheaper and it is always the wrong instinct on a variable influent.

---

### Q77. Tell me about the Cedarbrook regulatory timeline error in detail.

In 2022, Karen Delacroix asked whether the Cedarbrook design should anticipate tighter discharge criteria for the receiving water. I told her I did not expect the Division to move before 2026. I based that on their historical pace, their staffing, the queue of other priorities, and the informal sense of the room at technical meetings. It was a careful, well-reasoned forecast.

In April 2024 Angela Boothe confirmed the revised criteria would take effect the following cycle. We had designed to a number that was about to be superseded. The additional capital, versus what a criteria-flexible design would have cost, was roughly six to seven hundred and fifty thousand dollars. Not catastrophic. Entirely avoidable.

Three distinct errors, which I try to keep separate because they have different fixes.

**The forecast itself.** I treated a regulatory timeline like an engineering estimate — as though it were governed by throughput and resourcing. It is not. It is governed by attention, and attention is not predictable from outside the agency.

**Letting the forecast be a design basis.** Worse. Even a good forecast should not size a vessel. I should have handed Karen a sensitivity table and a choice.

**Not asking.** I never asked Angela in 2022 what direction the Division was headed. I assumed. She would have told me what she could, and the whole thing might have gone differently.

I sent the practice-wide version of this to the working group with my name on the example, deliberately not anonymized, and told Karen in person before the memo circulated.

---

### Q78. What did you get wrong about PyroClear?

Less than people assume about the technology, and more than I like about the schedule and the framing.

On the technology, our judgment was correct and pre-registered: we said in June 2021 that they failed the Gate 3 evidence bar for our matrix, we recommended only a conditional side-stream trial with exit criteria, and we told the client explicitly it was not a green light. The result confirmed the assessment.

What I got wrong: **trial duration**. Priya said in that June meeting that thirty to forty-five days might not reveal slowly developing chloride fouling. I told her to write it in as a residual risk we were accepting knowingly, which was the right process — but if the fouling had been slower, we would have produced a passing result on a technology that would have failed at full scale. We were lucky that the mechanism expressed fast. Luck is not a method. I should have negotiated a longer trial or a defined extension contingent on the fouling indicator, rather than a fixed window.

Second, **framing**. I let the program's public profile get ahead of the data. By 2021 there was conference interest in a pilot whose highest-risk element had not been trialed. I policed the marketing language, but I should have been slower to let the pilot become a story at all before Stage 3 had run.

Third, a smaller one: I did not require direct fluoride measurement from run one. The vendor's team added it at run five on their own initiative. That should have been in my exit criteria from the start, and it was an oversight, not a judgment call.

---

### Q79. When have you been too skeptical?

More than once since 2022, and specifically about destruction technologies as a class.

Marcus has caught me at it twice in clinic sessions. In one case I dismissed an electrochemical process on essentially Harbor Ridge grounds — fouling in a salt-laden matrix — when the process was chemically distinct, the matrix in question was not salt-laden, and the actual open question was completely different. I was pattern-matching on my own scar tissue rather than evaluating the case in front of me. He said so, correctly, in front of the group, and I conceded it in front of the group, which was important.

The subtler cost of over-skepticism is that it is invisible. When you wrongly recommend a technology, you get a failure with your name on it. When you wrongly decline one, nothing happens — the client installs carbon, the project proceeds, and the counterfactual never appears. So skepticism feels free, and it is not: the field's slow adoption of genuinely good options is partly built out of people like me being reflexively conservative and never being charged for it.

I also over-recommend pilots relative to what many competent practitioners would do. I know it, I have been told it, and I partially agree. Sometimes the answer really is "install GAC and move on."

My correction, such as it is: I state the bias out loud when reviewing anything in the affected category, and I ask someone else to argue the opposite case before I write a recommendation. That is a weak correction, but naming a bias is at least auditable by others, which an unnamed one is not.

---

### Q80. What rule of yours have you deliberately broken, and why?

The pre-registered decision rule, once, on a site where the rule turned out to be measuring the wrong thing.

We had written a threshold based on effluent concentration at a compliance point. Partway through, we determined that the compliance point itself had been mislocated relative to the property boundary in the underlying agreement — a records issue nobody had caught. The threshold was still being met, but it was being met at a location that did not govern.

Rigid adherence would have meant reporting a pass against a meaningless criterion. So we stopped, wrote a memo documenting exactly what we had learned and why the original rule was invalid, reissued the rule against the corrected point *before* looking at the data at the new location, and disclosed all of it to the client and the agency, including the original rule and the reason for the change.

That is the exception and it is narrow: you may change a decision rule when the rule is discovered to be invalid on grounds independent of the results — not when you dislike the results. The test I use is whether you would make the same change if the data were coming in favorably. If yes, it is a correction. If no, it is rationalization, and the fact that it feels principled means nothing.

The procedural protection is that the change must be documented, dated, justified, and disclosed before new data are examined. If you cannot do it in that sequence, you cannot do it. Everything that makes pre-registration valuable depends on the exception being rare, visible, and auditable.

---

### Q81. When should someone ignore your Five Gates framework?

When the decision is small, reversible, and cheap, the framework costs more than the mistake. Running five gates on a media supplier selection for a small carbon system is bureaucratic theater. Use judgment, buy the carbon.

When there is an emergency. If a drinking water supply has an acute problem, you take the defensible immediate action — bottled water, a wellhead treatment unit, taking a well offline — and you do the analysis afterward. Speed dominates optimality when exposure is ongoing. I have watched people gate-analyze their way through a week that should have taken a day.

When the framework is being used to avoid a decision. Gates can become a way of deferring indefinitely, because there is always another uncertainty. If someone is on their third gate-two iteration, the framework has become the problem.

And when the client's objective is genuinely non-technical. If the driver is public confidence, applying Gate 3 evidence grading to a communications problem produces an excellent answer to a question nobody asked. Name it as an optics objective and address it honestly, rather than dressing a communications need in engineering.

The framework's actual purpose is to prevent expensive, irreversible, low-information decisions. Where those three conditions are absent, it is overhead. I would rather someone internalize the purpose and drop the ceremony than run the ceremony without the purpose, which is the more common failure and the harder one to see.

---

### Q82. What advice would you give a young engineer entering this field?

Learn the fundamentals that do not move, and treat the contaminant of the moment as a case study rather than a specialty.

Mass transfer, sorption, hydraulics, geochemistry, statistics, and the discipline of data quality — those work on PFAS, and they will work on whatever the field is worried about in 2040. I moved from chlorinated solvents to PFAS without much difficulty because the fundamentals transferred; what did not transfer was every specific number I had memorized. Regulatory numbers move. Engineering fundamentals do not.

Second: get field experience early and take it seriously. Engineers who have never stood at a wellhead at six in the morning design things that cannot be built, sampled, or maintained. The best QA/QC people I know are people who have done the sampling badly once and felt it.

Third: learn to say "I do not know" early in your career, when it is cheap, so you can still say it when you are senior and it is expensive. The people who get into trouble are the ones who bluffed successfully at twenty-eight.

Fourth: write. Clearly, short, recommendation first. Careers in this profession are made by people who can explain a technical trade-off to a person who does not want to read it.

And finally: find the people who will tell you when you are wrong, and keep them close even when it is unpleasant. Elena has disagreed with me for twenty years and she is one of the most valuable professional relationships I have.

---

### Q83. What should a successor not copy from you?

Three things.

**My pilot reflex.** I recommend pilots in cases where a competent engineer would install proven technology and move on. It is a real bias with a real cost, and it is invisible because the counterfactual never shows up in a project file.

**My post-Harbor Ridge skepticism about destruction technologies.** It is scar tissue, not analysis. The correct posture is the framework applied fresh to each case, and I do not consistently do that in this one category.

**My meeting style, uncritically.** Socratic questioning works for me because I have thirty years of standing and people know I am not trying to embarrass them. The same technique from a newer principal, or applied to someone who is anxious, reads as interrogation. Priya should build her own register. Making someone defend a number three times is about ensuring they own the right level of uncertainty — if the technique does not achieve that, the technique is wrong, not the person.

I would add a fourth: my tolerance for slow, thorough work is subsidized by seniority. I can tell a client I need another quarter of data in a way that a mid-level engineer cannot, and if they copy my posture without my standing they will lose the argument and the client. Learn the underlying trade — what rigor is load-bearing — and pick your own battles.

What I would like copied: writing the decision rule before seeing the data, blanks at every event with a written consequence, disclosing bad news early, and publishing what did not work.

---

### Q84. How did the PFAS practice at this firm get built?

Accidentally at first, then deliberately.

Around 2010 sampling requests started arriving from airport and defense clients for compounds we had no protocol for. We handled them as extensions of existing site work. In 2013 the Cedarbrook data loss made it clear that "extension of existing site work" was not going to be adequate, and the sampling protocol came out of that — the first real artifact of a practice.

By 2015 I was fielding enough technology inquiries that ad hoc evaluation was not sustainable, so I built the readiness and site-fit screening framework, mostly to have a defensible, repeatable way to say no that did not depend on me personally being skeptical in a meeting.

In 2016 we formalized the PFAS Technical Working Group so the knowledge stopped living in individual project files. Priya joined that year. The working group's most valuable function turned out not to be technical standards but the intake log and the lessons-learned cross-referencing, which is how Ben caught the BrightWell pattern a decade later.

Harbor Ridge in 2020 to 2022 was the inflection. A publicized pilot with a published failure made us credible in a way marketing never could have, and it brought in the leachate and municipal work.

What I would tell someone building a practice: the durable assets were the protocol, the framework, the working group, and the failure archive. Not the projects. Projects end. The artifacts that let the next person make a good decision are what compounds.

---

### Q85. What lessons from chlorinated solvent work transferred to PFAS?

Most of the important ones.

**The CSM discipline.** I learned mass flux and plume architecture the hard way, on sites where the conceptual model was wrong and the remedy was consequently pointed at the wrong place. That lesson transferred perfectly: you cannot treat your way out of a bad CSM, and the technology conversation is downstream of understanding where the mass is.

**Source-versus-plume thinking.** Deciding whether you are attacking a source or managing a plume, and not confusing the two, is the same discipline regardless of compound.

**Skepticism about vendor performance claims.** The in-situ chemical oxidation era had exactly the same dynamics: a promising mechanism, enthusiastic vendors, bench data on clean matrices, and full-scale results that disappointed because the reagent was consumed by natural oxidant demand nobody characterized. That is structurally identical to background TOC competing for sorption sites. Different chemistry, same failure.

**Pump-and-treat optimization**, which is where I learned that O&M dominates lifecycle cost and that systems get designed by people who never operate them.

What did not transfer: the biology, obviously — there is no PFAS analogue to reductive dechlorination, which is exactly why destruction is hard and why separation dominates. And the persistence changes the time horizon: with solvents you could sometimes plan for an endpoint. With PFAS, the honest planning horizon on many sites is indefinite management, and that changes how you weigh capital against O&M dramatically.

The transferable meta-lesson is that every contaminant class goes through the same enthusiasm-and-correction cycle, and knowing where you are in that cycle is worth a great deal.

---

### Q86. What is the most under-appreciated risk in PFAS projects?

Residuals pricing over the life of the system, followed closely by analytical data quality.

On residuals: teams model a per-gallon or per-ton disposal cost from today's market and extend it twenty years, often as a fixed number in a spreadsheet nobody revisits. That pricing depends on facility acceptance policies, on transport markets, and on how many other sites are generating the same waste stream. If a facility stops accepting your stream — a business decision, not a technical one — you can be left with an operating system and nowhere for its residuals to go, which is an unbounded schedule and cost risk on an asset you cannot simply shut off.

The mitigation is unglamorous: qualify two pathways, get real waste profile approvals rather than verbal assurances, write the price uncertainty into the estimate as a range, and engineer for volume reduction, because volume is the multiplier on every disposal dollar.

On analytical data quality: PFAS results are exquisitely sensitive to sampling and laboratory practice at parts-per-trillion levels, and an entire program can be built on a dataset with a systematic bias nobody audits. I have seen decisions made on other parties' data where nobody could produce the blank history. If you cannot audit the QA/QC, you do not have data, you have numbers.

A third, honorable mention: precursor transformation. The mass you measure today is not necessarily the mass you will manage in ten years, and a design built only around the current analyte list is designed for a moving target.

---

### Q87. What has surprised you most in your career?

How rarely the technology is the hard part.

I came out of a doctorate in sorption chemistry expecting the difficulty to be scientific. Almost none of it has been. The difficulty is that objectives are unstated, that data quality is fragile, that residuals are unpriced, that organizations cannot deliver bad news upward, and that decisions get made socially and justified technically afterward. The chemistry, by comparison, behaves.

The second surprise: how much value comes from writing things down in advance. Pre-registered decision rules are almost embarrassingly simple, and they are the single highest-leverage practice I have. Nobody in graduate school suggested that the most important engineering artifact I would produce was a paragraph of if-then language written before any data existed.

Third: how well honesty works commercially. I expected publishing a failure to cost us something. It brought in work. Clients and regulators are so accustomed to being managed that a straight account of a bad result is genuinely differentiating. I would not have predicted that at thirty.

And a smaller one: how much of senior practice is emotional labor. Holding a room where a client is frustrated, a vendor is defensive, and a junior engineer is frightened of being wrong — and keeping everyone honest anyway — is most of what a principal actually does. Nobody trains you for that, and it is not in any technical framework I have written.

---

### Q88. How do you want your mistakes documented for the people who come after you?

With names, numbers, mechanisms, and the specific practice change — not as morals.

A lesson that says "be careful about regulatory assumptions" is useless. A lesson that says "in 2022 Sarah told Meridian she did not expect criteria movement before 2026; criteria moved in 2024; the cost was six to seven hundred fifty thousand in avoidable capital; the diagnosis was letting a forecast function as a design basis; the practice change is that criteria sensitivity is a required section in every design memo and we no longer give clients timing predictions" — that one can actually be used, argued with, and tested.

I want them in living documents that new work is checked against, not archived PDFs. Daniel's intake log cross-referencing is the model: every new vendor intake gets checked against prior lessons-learned memos, which is how Ben recognized the BrightWell aggregation pattern from the NovaSorb file seven years earlier.

I want my name attached, not anonymized. Anonymous lessons become boilerplate that nobody reads. A lesson with a person's name on it is a story, and stories survive.

And I want the failure archive to have an owner with authority, because everyone remembers that Harbor Ridge succeeded as a decision process and fewer remember precisely why the destruction step failed. The specifics are what prevent the repeat. Without an owner, that content decays into a folder in six months and a memory in two years.

One caution I would add for them: do not treat my mistakes as the complete list of ways to fail. They are the ways *I* failed.

---

### Q89. What organizational practices should outlast you?

Four, in priority order.

**The decision rule requirement.** Pilot and treatability work plans must contain pre-registered numeric decision rules with a metric, a threshold, a sustain condition, and a consequence. Make it a required template section, because it is the first thing dropped under schedule pressure and its benefit — a crisis that never happened — is invisible.

**Blank discipline with a written consequence.** Blanks at every event, no "as appropriate," and an invalidation rule with no interpretive wiggle room.

**The technology readiness clinic.** Monthly, live vendor claim, walked through the gates in real time with junior staff doing the work. Documents transfer facts; the clinic transfers judgment. It needs to be in someone's utilization plan or it will quietly die within a year of my leaving.

**Criteria sensitivity in design memos.** Current, moderately tighter, aggressively tighter, with the decisions that flip in between. This came out of my Cedarbrook error and it should outlast the memory of the error.

Two supporting conditions. The failure archive needs an owner with authority. And leadership has to provide cover the first several times someone publishes a negative result, because that took me twenty years of standing to be able to do and Priya and Marcus will need it granted rather than earned.

What I do not care about surviving: my specific frameworks by name. If someone renames the Five Gates and improves them, excellent. The practices matter; the branding does not.

---

### Q90. What would you do differently if you started over?

**Publish failures earlier.** I sat on useful negative results for years because I did not have the standing to absorb the professional cost. In hindsight I over-estimated that cost considerably.

**Build the succession earlier.** I started deliberately transferring the practice around 2023. It should have been 2018. Priya was ready for more than I was giving her for at least two years before I noticed, largely because she was too useful in her current role — which is the standard reason good people get held back, and it is not a good reason.

**Spend less time on committee work that produced documents nobody used,** and more on the clinic format, which transfers judgment. I would trade half my panel hours for twice the clinic sessions.

**Learn cost estimating properly and early.** I came up as a technical specialist who thought cost was somebody else's discipline. Nearly every decision that matters is a cost decision wearing technical clothing, and I was thirty-eight before I could build a lifecycle model I trusted.

**Be less impatient with the community-facing work.** I am poor at projects driven by public perception, and I have treated that as a personality fact rather than a skill deficit. It is a skill deficit. Lindenmere deserved better engagement than my instincts provided, and Marcus covered for me.

What I would not change: the insistence on data integrity, the willingness to tell vendors and clients uncomfortable things, and taking the Harbor Ridge pilot slowly enough to do it properly.

---

### Q91. How should someone handle a situation where they suspect data problems?

Stop, isolate, and escalate before you interpret. In that order, and quickly.

**Stop** using the suspect data in any downstream product — no draft figures, no client update, no "preliminary" number in an email that will be quoted back to you in a year.

**Isolate** the scope: which events, which locations, which analytes, which laboratory batches. Get the blank results, the chain of custody, the field notes, and the laboratory case narrative. Most suspicions resolve one way or the other within a day once you have those four things in front of you.

**Escalate** to the project manager and the QA reviewer immediately, even before you know whether the problem is real. The failure mode is a junior engineer investigating quietly for three weeks hoping it resolves, during which the data get used. Nobody has ever been in trouble on my projects for raising a data concern that turned out to be nothing. People have been in trouble for sitting on one.

Then, if the problem is real: determine the affected scope conservatively, notify the client — early, with the resampling plan already drafted — and if it touches a regulatory submittal, notify the agency. Do not wait to have a complete explanation before disclosing; "we have identified a QA issue affecting these events, here is what we know and when we will know more" is a perfectly professional communication.

And resample rather than reason around it. The temptation to salvage is enormous, especially at the end of a season. One bad blank invalidates a season of work if you let it slide.

---

### Q92. What do you tell someone who has just made a significant error?

First, that they are still employed and I am not angry. People cannot think while they are calculating their exposure, and the first ninety seconds determine whether you get an accurate account or a defensive one.

Then, in order: what exactly happened, what is the current exposure, what needs to happen in the next twenty-four hours to contain it, and only afterward, why it happened. Diagnosis before containment is a luxury and it also tempts people to construct a story.

Then I want them to own the communication, with support. If it goes to the client, they draft it and I review; if the situation warrants, I make the call with them on the line rather than instead of them. Being handled — having the error taken away and cleaned up by a principal — is how people learn that errors are shameful and should be hidden, which is precisely the culture that produces the next, larger error.

Then the diagnosis, aimed at the system rather than the person. Almost every significant error I have seen was enabled by a procedural gap: a vague phrase in a work plan, a check nobody owned, a number with no provenance. Find the gap, fix the template, and the fix outlives the individual.

Finally, I tell them one of mine, in specifics, with the number attached. Not to be reassuring but because it is true and because the demonstration that senior people make expensive mistakes and describe them plainly is the thing that keeps a team honest.

---

### Q93. How do you build a technical culture where people admit uncertainty?

Reward it visibly and repeatedly, in front of others, especially when it is inconvenient.

Elena told me the Harbor Ridge CSM was a six out of ten in a room where seven would have been more comfortable and where her doubt complicated a design workshop I had scoped narrowly. I thanked her for it in the meeting, out loud, and I said explicitly that this was exactly the kind of thing I wanted surfaced now and not in month six. Then the design absorbed her doubt — a checkpoint and an influent trigger — so she could see her uncertainty produce an engineering response rather than an argument. Fourteen months later the trigger fired and she was right.

Daniel told me his sampling frequency was "roughly what we did on a prior pilot" with no site-specific justification. I told him I appreciated that more than a made-up justification, and then made him go derive the number. Both responses teach the same thing: honesty about what you do not know is treated as competence, not weakness.

The counter-practices matter as much. I ask for confidence numbers rather than opinions, because "one to ten" makes hedging harder. I ask the person closest to the work to speak first, because senior opinion offered first collapses the range of what juniors will say. And I try to state my own uncertainty and my own biases in front of the group, because a principal who is never visibly unsure has told everyone that being unsure is a status problem.

The hardest part is what happens when honest uncertainty costs money. That is the only test that counts.

---

### Q94. What does good mentoring look like in a technical practice?

It looks like a person owning work that is slightly too big for them, with a safety net they can feel but not lean on.

Concretely, the sequence I use: give them the piece, make them defend the numbers, let them present it to the client themselves, review rather than author, and be visibly behind them when it goes wrong. Priya presents the cost model to Karen's capital committee because she has better command of it than I do; the client is better served and Priya is being built at the same time.

The specific habit I work hardest to break is looking at me before answering. Priya did it twice at the Norwood meeting when Doug challenged a number, and both times she had the better answer already. She was checking whether she was allowed. So I told her that for the next year I would not answer a technical question in her scope in a client meeting — if she looked at me, I would look back pleasantly and say nothing. Uncomfortable exactly once.

Good mentoring is also specific praise before hard edits, and hard edits that are lessons rather than corrections. Every review comment is a lesson or it is wasted. "Delete 'as appropriate'" with two paragraphs on why vague language collapses under field pressure is worth more than fifteen tracked changes.

And it means showing them the judgment calls that could have gone either way. I told Priya explicitly that the Norwood pre-treatment choice was a genuine gray area and a competent engineer could have chosen differently. Mentees who only ever see decisions that worked learn that good engineers are always right, which is the least useful lesson available.

---

### Q95. How do you know when someone is ready to run a project alone?

When they tell me about a problem before I ask, with the diagnosis and a proposed action already attached. That is nearly the whole test.

The technical competence question is usually easy and usually answered a year before I act on it. What takes longer is judgment under pressure: whether they can hold a client's frustration without conceding technically, whether they can say "I do not know yet, and here is what it costs to find out" to someone who wants certainty, and whether they escalate on trend rather than waiting for the outcome.

Second signal: they disagree with me in front of others and hold the position under pushback. Marcus telling me in a clinic that I was pattern-matching Harbor Ridge onto a chemically distinct process — in front of the group, correctly — is a marker of readiness, not insubordination.

Third: their work has provenance. When I ask what a number is based on, the answer is a dataset and a rationale rather than "that is what we used last time."

The last one is the hardest to see: do they protect the parts of the process that are invisible when they succeed? Blanks, decision rules, residuals pricing. Under a deadline, a not-ready engineer drops those first, because nothing appears to happen when you do.

When I see all four, I hand it over and get out of the room. Staying "available" is often the thing that prevents the last step of the transition — the client keeps calling me, and the transfer never completes.

---

### Q96. What technical debates in this field do you think are unresolved?

Four I would flag, without pretending I have the answers.

**Destruction at practical scale and cost.** The chemistry works in several processes. Whether any of them can run reliably, on real concentrated matrices with real salt and organic loading, at a cost that competes with off-site disposal, over years rather than months — that is genuinely open, and my own view is unreliable here because of Harbor Ridge.

**Short-chain management.** We are much better at long-chain compounds than short-chain ones, and the short-chain fraction increasingly governs compliance. Whether the answer is better selective media, different separation processes, or accepting different endpoints is not settled.

**How to treat precursors in remedy design.** The mass that transforms over time is real and is usually handled by ignoring it or by a conservative multiplier. Neither is satisfying.

**The endpoint question.** What does "done" mean at a site where the compounds do not degrade meaningfully and the criteria may keep tightening? Much of our practice implicitly assumes indefinite management, and I am not sure the profession has been honest with clients about what that means financially over fifty years.

A fifth, less technical: whether pilot-based decision-making is affordable at the scale of the problem. There are far more impacted sites than there is money or expertise to pilot them. What the responsible shortcut looks like — how you transfer knowledge from a good pilot to a hundred sites that will never have one — is a question I do not think anyone has answered well, including me.

---

### Q97. What questions should someone always ask before recommending a technology?

Nine, and I am rigid about all nine.

1. What is the objective — mass, compliance, containment, closure, or optics?
2. Where has this run at field scale, on what matrix, for how long, and who measured it?
3. What is the compound-specific performance, particularly short-chain?
4. Is there a measured, closed mass balance?
5. What fouls it, and what is in our influent that was not in theirs?
6. What is the residual stream, where does it go, what does that cost, and is there a second pathway?
7. What is demonstrated throughput and uptime, as opposed to nameplate?
8. What is the operator burden, and what happens at 2 a.m. on a Sunday?
9. What is the all-in cost per unit volume at demonstrated performance, over the actual expected duration, and what assumption is that most sensitive to?

Then one more, which is really a meta-question: what is the cheapest test that would distinguish "this works here" from "this does not," and can we afford it?

If a vendor cannot answer four through seven, the conversation is over regardless of how good two and three look. Those are the questions that separate a technology that works in a demonstration from one that works on a site.

And I would add a discipline about how you ask: ask the same question three times in different forms and watch whether the answer holds its shape. The drift from "demonstrated" to "expected" almost never appears on the first answer.

---

### Q98. What is the difference between a good pilot and an expensive experiment?

A decision rule and an off-ramp.

An expensive experiment collects data. A pilot resolves a decision. The distinguishing artifact is a written, numeric, pre-registered rule that says what each outcome means and what will be done about it — and a defined off-ramp, with an owner and a date, that says what happens if the answer is no.

The tell that you have an experiment: nobody can tell you what result would cause the project to stop. If every possible outcome leads to "continue with modifications," you are not testing anything, you are conducting a demonstration and paying pilot prices for it. Design the pilot to be able to fail. If it cannot fail, it is not a pilot.

The second tell is scope creep of curiosity. Interesting questions attach themselves to pilots — additional analytes, additional operating conditions, a side test somebody wants. Each is defensible and collectively they consume the budget that was supposed to answer the actual question. I allow curiosity only where it is cheap and does not compromise the primary comparison.

The third is who owns success criteria. If the vendor defined the metric, the measurement point, or the sustain condition, the result will be favorable and uninformative.

Harbor Ridge cost about $375K and produced a clean no on the destruction step, a clean yes on stages one and two, sizing data that reduced our full-scale capital estimate, and a published dataset the field could use. That is a pilot. The same money spent watching a skid run without pre-registered criteria would have produced a slide deck.

---

### Q99. What do you wish clients understood better?

That the expensive part is not the investigation, it is the twenty years of operation that follows a decision made carelessly in a single afternoon.

Clients experience investigation and pilot costs as friction — real money spent to produce paper. The full-scale system feels like the actual project. But the capital cost is usually a minority of lifecycle cost, and nearly every large O&M number is the consequence of a decision made early, quickly, on thin information. A $375K pilot that changes a $9M design and its twenty-year residuals pathway is the cheapest money on the project. A pilot study is cheaper than a failed cleanup.

Second: that uncertainty is a property of the site, not a failure of the consultant. When I say "I do not know yet, and here is what it costs to find out," clients sometimes hear evasion. It is the most honest sentence in the profession, and the alternative — a confident number that changes later — is much more expensive for them.

Third: that residuals are the real long-term liability, and that the cheapest treatment option frequently generates the most expensive waste stream. Compare lifecycle, including the disposal of whatever your pre-treatment produces.

Fourth: that regulatory numbers will move, and the cheap response is designing for flexibility rather than predicting the future. I learned that one by getting it wrong at Cedarbrook and charging a client for the lesson.

And finally: tell your consultant the real objective. If it is a transaction date or a board meeting, say so. We can engineer to that. We cannot engineer to an objective you have not stated.

---

### Q100. What is the one thing you would most want preserved from your career?

The habit of writing the decision rule down before you look at the data.

Everything else I have built — the readiness framework, the sampling protocol, the treatment train architecture — is replaceable, and most of it will be improved on by people smarter than me within a decade. That one habit is not fashionable, is not technically sophisticated, and is the single practice that most reliably prevents expensive self-deception.

It is powerful because it works against the specific way engineers fail. We are not usually dishonest and we are rarely incompetent. We are, however, extraordinarily good at constructing a reasonable story for data we have already seen. Every person on a project has a stake in the answer — the vendor, the client, the schedule, and most of all the engineer who recommended the approach. Deciding the threshold in advance is the only real defense, and it is free.

It also converts a bad result from a catastrophe into an output. Harbor Ridge's destruction step failed, and because the criterion was written in 2020 and shown to the regulator before we had data, the failure was a finding — publishable, defensible, useful to the whole field — rather than an embarrassment to be managed. That transformation is entirely the product of a paragraph written before anyone knew anything.

So: write it down. Metric, threshold, sustain condition, consequence. Show it to the people who will be tempted to reinterpret it later, including yourself. Then honor it in both directions, especially when it is inconvenient, and change it only when the rule is discovered to be invalid on grounds independent of the results.

That is the whole inheritance. Push back on any of this.
