> **SYNTHETIC DOCUMENT — FICTIONAL CONTENT.** Invented artifact for the NJIT Fall 2026 "Knowledge Factory" capstone, sponsored by Langan. No real people, companies, agencies, sites, dockets, published studies, or regulatory programs are depicted. All vendors, sites, agencies, criteria, and programs named here are fictional.

# Lessons Learned — PFAS and Emerging Contaminants

**Author:** Dr. Sarah Mitchell, PE — Principal, Environmental Engineering
**Audience:** Langan PFAS Technical Working Group; successors to the emerging contaminants practice
**Status:** Living document. Last substantive revision September 2026. Owner after December 2026: Priya Raghunathan.
**Purpose:** A consolidated record of what this practice has learned the hard way between 2010 and 2026, written so that a competent engineer who never met me can avoid repeating it.

---

## How to use this document

Each lesson has the same structure: the lesson, where it came from, why it is true mechanistically, and the practice change it produced. Read the practice change first if you are in a hurry.

Cross-reference this document against `Known_Mistakes_and_Failure_Analysis.md`, which covers my errors specifically, and `Project_Retrospective_Harbor_Ridge_AFFF_Area_PFAS_Treatment_Pilot.md`, which covers the landmark project in depth. New vendor intakes should be cross-referenced against all three as a standing PFAS-TWG step.

Push back on any of this. These are the best judgments available in 2026, not scripture.

---

## PART A — DATA AND SAMPLING

### A1. Vague QA language is where discipline dies.

**Lesson.** Never write "as appropriate," "as needed," or "as warranted" into a sampling plan. Write the rule, the number, and the consequence.

**Origin.** Cedarbrook Municipal Airport, 2013. We lost a full quarterly round — approximately six weeks of field time and roughly $90,000 of Meridian Aviation Group's money — to a cross-contamination pathway in the sampling train. Field and equipment blanks that would have caught it early were being collected "as appropriate."

**Mechanism.** Discretionary QA decisions get made at 6:40 a.m. in a cold truck by whoever is tired, and they always resolve toward fewer blanks. A rule that cannot survive a tired person at dawn is not a rule.

**Practice change.** Field blank and equipment blank at every sampling event, trip blank in every cooler, no exceptions clause. A written deviation memo signed by the project engineer if one is skipped. And a stated consequence: one detection above the reporting limit in an associated blank invalidates the event; we resample. We do not average, footnote, or interpret around it.

### A2. Ultra-trace analysis means the world is your contamination source.

**Lesson.** At parts-per-trillion levels, contamination pathways include sampling equipment, tubing, containers, tape, field clothing treatments, personal care products, food packaging, and the laboratory's own sample sequence.

**Mechanism.** There is no way to reason your way to which results remain valid once a blank hits, because contamination is not uniform and cannot be honestly subtracted.

**Practice change.** A written materials-exclusion list covering the entire train; a documented decontamination sequence; dedicated equipment for concentrate streams that is never shared with low-level sampling; explicit laboratory instructions on dilution and run sequencing when concentrate samples are submitted alongside groundwater samples from the same project.

### A3. Data quality objectives are written backward from a decision, not forward from a sampling plan.

**Lesson.** State the decision in one sentence first. If you cannot, your DQOs are decorative.

**Practice change.** Every QAPP review begins with "what decision does this data support, and what result would change it?" Reporting limits, frequency, and spatial coverage are then justified against that answer, not against precedent.

### A4. You cannot rely on data you did not generate and cannot audit.

**Lesson.** Another party's PFAS dataset is not evidence until you have seen their protocols, blank history, chain of custody, laboratory, and method.

**Origin.** Recurring, most sharply at Ashfield Works, where counsel asked for our interpretation of an adjacent facility's groundwater dataset.

**Practice change.** We do not characterize third-party data as a finding. We will, on request, write a memo listing the specific verification steps required before reliance. That memo is honest work; an opinion on uncontrolled data is not.

---

## PART B — SITE UNDERSTANDING

### B1. You cannot treat your way out of a bad conceptual site model.

**Lesson.** Technology selection is downstream of knowing where the mass is, what the flux is, and what else is in the water. A CSM that cannot generate a falsifiable prediction is a description, not a model.

**Origin.** Learned first on chlorinated solvent sites between 2004 and 2009, confirmed at Harbor Ridge in 2020–2021.

**Practice change.** Ask for a numeric confidence rating from the hydrogeology lead — "one to ten" — and design around the answer rather than arguing with it. At Harbor Ridge, Elena Vasquez rated CSM confidence at six and flagged a possible second source near the former truck decon apron. We did not redesign the extraction system; we added a mid-pilot CSM checkpoint and an influent variability trigger. Fourteen months later, in May 2021, the trigger fired on a 38% step change with no ramp. The design absorbed a known unknown instead of being surprised by it.

### B2. Influent variability kills more pilots than technology failure does.

**Lesson.** Pilots are designed around the influent that existed when the work plan was written. Sites do not cooperate.

**Practice change.** Sample influent more frequently than feels necessary, and write an automatic trigger: if any two consecutive influent samples differ by more than a defined percentage on total mass loading, sampling frequency increases immediately regardless of schedule and the CSM checkpoint convenes. Derive the percentage from the site's own variance data, not from a round number on a slide.

### B3. Seasonality will find you.

**Lesson.** A design based on less than four quarters of characterization is a bet on the season you sampled.

**Origin.** A 2016 manufacturing site (outside the current portfolio) where I sized an adsorption system to a mean derived from dry-season data. Spring recharge roughly doubled influent concentration and media consumption with it. The system worked; the O&M budget did not.

**Practice change.** Fewer than four quarters of characterization requires either an explicit range in the cost estimate or a signed statement of the uncertainty being accepted and by whom. A risk written into a memo but not designed for is documented, not managed.

---

## PART C — TREATMENT AND TECHNOLOGY

### C1. The concentrate is the project.

**Lesson.** Every water-side PFAS technology in commercial use is a separation technology. Nothing upstream destroys anything; it changes the form, volume, and handling cost of the problem. Design the residuals pathway first, then the water side.

**Practice change.** No treatment design memo is complete without: streams generated, volumes, waste classification, at least two qualified disposal pathways confirmed by waste profile approval, current pricing, and price exposure over the system life.

### C2. Aggregated performance claims hide short-chain failure.

**Lesson.** A blended removal percentage across compound classes is a presentation choice, not a performance claim.

**Origin.** NovaSorb Materials, 2019: a 96% headline that fell into the fifties for short-chain compounds when disaggregated. BrightWell Innovations, 2026: 98% "across the full range of chain lengths," aggregated, vendor bench data only. Seven years apart, structurally identical.

**Mechanism.** Short-chain compounds are more soluble, less surface-active, less strongly sorbed. They travel farther, partition to foam less efficiently, break through media earlier, and can be displaced off carbon by later-arriving long-chain compounds — producing effluent above influent for a period.

**Practice change.** Always request compound-specific data. Treat any blended percentage as a question, not an answer. Plot breakthrough curves compound by compound; a total-PFAS curve looks flat while the compliance-driving compound is already through the bed.

### C3. Fouling is solved upstream, and the upstream solution has its own waste stream.

**Lesson.** On real sites, the difficulty is rarely PFAS chemistry. It is iron, manganese, TOC, hardness, solids, and biology.

**Origin.** Norwood Falls Plant, 2023. Carbon fouling out in half its expected life; the client wanted a bigger vessel. Bigger vessel is not a fix when the problem is loading rather than capacity. The fix was oxidation-filtration pre-treatment, selected on lifecycle cost per thousand gallons *including backwash sludge disposal*.

**Practice change.** Full influent characterization before technology selection, including the parameters nobody orders: iron speciation, manganese, TOC, alkalinity, hardness, chloride, sulfate, solids. Compare pre-treatment options on lifecycle cost inclusive of their own residual streams.

### C4. Chloride is the parameter that decides thermal and oxidative processes.

**Lesson.** Salt loading in spent regenerant is not a detail. It governs fouling, corrosion, throughput, and therefore cost.

**Origin.** Harbor Ridge Stage 3. PyroClear's unit had genuinely credible chemistry and real field runs — on AFFF-impacted groundwater concentrate with a fraction of our chloride. Twelve qualifying runs on our matrix averaged 87.4% destruction efficiency against a 95% criterion, with fouling as the mechanism.

**Practice change.** Any evaluation of a downstream thermal, oxidative, or electrochemical process requires the chloride profile of the actual feed stream, and vendor performance data on a comparable chloride loading, before a trial is scoped.

### C5. Demonstrated is not nameplate.

**Lesson.** Use demonstrated throughput and demonstrated uptime in every economic analysis. Fixed costs do not scale down.

**Origin.** PyroClear, June 2021: 200 gal/day design capacity versus 60–80 gal/day demonstrated; $40/gal at design rate versus $90–110/gal at demonstrated rate.

**Practice change.** Client-facing cost material carries the demonstrated-rate figure. The design-rate figure may appear alongside it, never alone.

### C6. Regenerable versus single-use is decided by loading rate and residual cost, not media price.

**Lesson.** Regeneration reduces media consumption and creates a concentrated, salt-laden liquid stream plus an operator competency requirement. That stream is the hidden cost, and at Harbor Ridge it was also the cause of the downstream failure.

**Practice change.** Run total annualized cost including regenerant management at real disposal pricing across three loading scenarios, then apply a non-economic check: can this client's operations organization actually run this? A polymer plant with chemical operators, probably. A village public works department with two staff and a snowplow schedule, no.

### C7. Do not transplant a treatment train from one archetype to another.

**Lesson.** The Harbor Ridge train is not the answer to landfill leachate.

**Origin.** Beacon Hollow Landfill, 2023. High TOC, high ammonia, high alkalinity, strong seasonality. Organic carbon competes for every sorption site and destabilizes foam; media life assumptions from a comparatively clean groundwater matrix are wrong by an embarrassing factor.

**Practice change.** Bench treatability on real site water before technology selection, designed to eliminate options rather than confirm a favorite. A bench program with no elimination criteria produces three "promising" options and no decision.

---

## PART D — PILOTS AND DECISIONS

### D1. Write the decision rule down before you see the data.

**Lesson.** The single highest-leverage practice in the discipline. Metric, threshold, sustain condition, consequence — written, numeric, agreed, and ideally shown to the regulator before data collection.

**Why it works.** Engineers are not usually dishonest and rarely incompetent, but everyone is extraordinarily good at constructing a reasonable story for data they have already seen. Everyone on a project has a stake in the answer, most of all the person who recommended the approach.

**Practice change.** Required section in all pilot and treatability work plans. It is the first thing dropped under schedule pressure because its benefit — a crisis that never happened — is invisible.

### D2. Design the pilot to be able to fail.

**Lesson.** If no result would stop the project, it is a demonstration at pilot prices. A good pilot has an off-ramp with an owner and a date.

### D3. Never let a vendor define the success criteria — including the metric.

**Lesson.** Vendors rarely propose criteria outright. They define the metric: destruction efficiency rather than mass balance closure, blended removal rather than compound-specific, uptime excluding scheduled maintenance. By the time you argue the threshold, you have accepted their definition of what is measured.

**Practice change.** We define metric, measurement point, measurer, sustain condition, and consequence, then tell the vendor in writing before mobilization. Include the terms in the body of the transmittal, not only the attachment. And "no mid-trial renegotiation" — a trial that can be extended until it succeeds is a purchase with extra steps.

### D4. Test on aged material, not only fresh.

**Lesson.** Full scale will not feed a downstream process immediately. Storage, settling, film formation, and scale are real.

**Practice change.** Aged and fresh feed are separate qualifying conditions in any concentrate-related trial, with the aging duration stated in days.

### D5. Duration is set by the mechanism, and where budget will not cover the mechanism, say so in writing.

**Lesson.** A 30–45 day trial may be structurally incapable of detecting a slowly developing fouling mechanism. Priya Raghunathan raised exactly this in June 2021; we accepted it as a written residual risk. The mechanism happened to express quickly. Luck is not a method.

**Practice change.** State the detection limitation of the trial duration in the work plan as an accepted risk, and where possible negotiate a conditional extension tied to a leading indicator (e.g., differential pressure slope) rather than a fixed window.

### D6. Instrument for the failure mode, not for the report.

**Lesson.** Differential pressure trend is the cheapest and earliest fouling indicator available. At Harbor Ridge the vendor's own DP logs showed the fouling slope months before the efficiency data made it undeniable.

**Practice change.** Require daily logging and weekly transmittal of process trend data during vendor trials, as a contract term.

---

## PART E — REGULATORY AND CLIENT

### E1. Bring bad news first, in person, with the data.

**Lesson.** Voluntary disclosure of something that hurts buys more durable credibility than a decade of clean submittals, because it demonstrates the thing you cannot demonstrate in good times.

**Origin.** September 15, 2022 MSEA/RECO coordination call. We opened by stating the Stage 3 underperformance in the first thirty seconds. Dennis Krall's response: he would much rather have bad news early and useful than a polished report six months later that glossed over it.

**Practice change.** Disclosure meetings are requested by us, structured as finding → basis → mechanism → consequence → proposal → ask, with supporting datasets offered as appendices before being requested. Do not lead with mitigation; it reads as minimizing. Do not use a disclosure meeting to ask for something you would not otherwise have asked for.

### E2. Design for the cheapest path to a tighter number; never forecast timing.

**Lesson.** Regulatory numbers move. Engineering fundamentals do not. Direction of travel and sensitivity are legitimate professional products; dates are not.

**Origin.** Cedarbrook, 2022–2024. I told Meridian I did not expect criteria movement before 2026. Movement occurred in 2024. Roughly $600–750K of avoidable capital followed, because a forecast was allowed to function as a design basis.

**Practice change.** (1) No client-facing regulatory timing predictions. (2) A criteria sensitivity table is a required section in every treatment design memo — current criterion, moderately tighter, aggressively tighter, with the decisions that flip in between. (3) Build hydraulic capacity, footprint, electrical provision, and tie-ins for a polish step without installing it; that converts a 12–18 month redesign-permit-construct cycle into a 6–8 week retrofit. (4) Ask the agency about direction of travel, openly, early — and never characterize an informal comment as agency position.

### E3. Establish scope boundaries at kickoff, in writing.

**Lesson.** Declining to opine at closeout is difficult; declining consistently for six years because you said so at kickoff is easy.

**Origin.** Ashfield Works, 2019 kickoff letter to counsel's environmental liaison: what we will do, and what I will never opine on (liability, allocation, insurance, disclosure timing, standard of care, other parties' uncontrolled data).

### E4. Reaffirm the objective out loud when a program is drifting.

**Lesson.** Objectives drift quietly — compliance becomes transaction-readiness becomes public confidence — and nobody sends a memo, while the engineering team keeps optimizing for the original.

**Practice change.** Open a strategy meeting by asking what the program is for *right now*, get the client to say it back, and put it in the record. At Norwood in November 2023 this single question is what allowed the bigger-vessel non-fix to be rejected.

### E5. Never say "safe."

**Lesson.** For public-facing communication: state the number, the criterion, and the action. Never promise a date you do not control — promise the next update, not the answer. Say the worrying thing before someone else does.

**Origin.** Lindenmere Wellfield, 2021 board meeting preparation with the Public Works Director.

---

## PART F — PRACTICE AND PEOPLE

### F1. Publish what did not work.

The field is saturated with success case studies, which are commercially useful and informationally thin. A documented failure transfers a mechanism and a boundary condition. It also draws a bigger room, because everyone in it faces the same decision. Send the draft to the vendor first, retain editorial control, offer to publish their response verbatim, and state fairly where they were straight with you.

### F2. Escalate on trend, not on outcome.

If the trend is clear, the people who make staffing, pricing, disclosure, and publication decisions have more options now than they will at close-out. Escalation format: situation, read with a probability attached, exposure across relationship / reputation / liability, intended action, and the specific decision needed — including "if you want to overrule me, do it now."

### F3. Credit flows down.

Junior staff present their own work at client meetings and author the client-facing language; the principal reviews rather than authors. This is not generosity — a client who can interrogate the analyst directly is better served, and the habit of looking to the principal before answering must be killed while there is still a principal in the room to kill it.

### F4. Cross-reference every new technology intake against the failure archive.

New vendor claims are better dressed than old ones; polish and evidence quality are not correlated and may be inversely related. The intake log with lessons-learned cross-referencing is what allowed a staff engineer in 2026 to recognize a 2019 pattern.

### F5. Name your biases out loud so others can correct for them.

Mine, on the record: I over-recommend pilots relative to what a competent practitioner would do; and since 2022 I am unfairly skeptical of destruction technologies as a class. Successors should correct for these actively rather than inherit them. An unnamed bias is unauditable.
