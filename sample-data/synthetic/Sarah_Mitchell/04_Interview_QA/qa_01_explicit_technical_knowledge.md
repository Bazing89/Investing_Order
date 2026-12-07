> **SYNTHETIC DOCUMENT — FICTIONAL CONTENT.** Invented artifact for the NJIT Fall 2026 "Knowledge Factory" capstone, sponsored by Langan. No real people, companies, agencies, sites, dockets, or studies are depicted. All vendors, sites, agencies, and programs named here are fictional.

# Interview Q&A — Part 1 of 4: Explicit Technical Knowledge

**Interviewee:** Dr. Sarah Mitchell, PE — Principal, Environmental Engineering
**Interviewers:** Priya Raghunathan, PE; Ben Ostrowski, EIT (knowledge capture sessions, Jan–Aug 2026)
**Scope:** Q1–Q25 — treatment technology, treatment train design, pilot mechanics, sampling QA/QC, data interpretation, cost modeling.

---

### Q1. Walk me through how you think about a PFAS treatment train from scratch.

Start at the end, not the beginning. The first question is not "what removes PFAS," it is "where does the PFAS end up, and who owns it for the next twenty years." Every water-side technology in this space is a separation technology, not a destruction technology. Granular activated carbon moves PFAS onto carbon. Ion exchange moves it onto resin. Foam fractionation moves it into a small volume of very concentrated liquid. None of them make the problem disappear; they change its form, its volume, and its handling cost.

So my sequence is: define the objective at the discharge point, characterize the influent honestly including everything that is not PFAS, then pick the smallest number of unit operations that gets you there, then design the residuals pathway, and only then go back and check that the front end is affordable. Most trains I review were designed in the opposite order — someone picked a technology they liked, sized it, and treated residuals as an afterthought line item.

The architecture that has held up for me is: pre-treatment for whatever fouls things, a bulk-removal or pre-concentration step, a polish step sized for the compliance number, and a defined residuals pathway with a real price attached. If any of those four is missing from a design memo, the memo is not finished. The concentrate is the project. Everything upstream is comparatively easy.

---

### Q2. When do you choose granular activated carbon over ion exchange?

Ask three questions: what is the compound distribution, what is the water quality, and what is the operator's tolerance for complexity.

GAC is the workhorse. It is robust, operators everywhere understand it, changeouts are routine, and vendors are plentiful. It performs well on long-chain compounds. Its weakness is short-chain compounds, which break through early and can even displace off the bed, and competition from background organic carbon, which eats capacity you thought you had for PFAS.

Ion exchange, particularly PFAS-selective resin, generally gives you longer bed life per unit volume and better short-chain performance. You pay for that in resin cost, in sensitivity to certain co-constituents, and — if you go regenerable — in the regeneration system and the spent regenerant stream, which is a concentrated, salt-laden liquid you now have to manage.

So my rule of thumb: if the water is relatively clean, the compound suite is long-chain dominant, the flow is modest, and the operator is a municipal crew who wants boring, GAC. If short-chain compounds drive compliance, or the flow is large enough that media volume dominates cost, ion exchange usually wins. And frequently the right answer is both, in series — bulk removal on carbon, polish on resin — because it lets you protect the expensive media with the cheap media.

What I will not do is choose from a table. Isotherm behavior in your actual matrix, established at bench scale, beats any generic ranking.

---

### Q3. What does foam fractionation actually do well, and where does it fail?

Foam fractionation exploits the fact that PFAS are surfactants — they migrate to the air-water interface. Bubble air through the water, the compounds concentrate in the foam, you collect the foamate, and you have moved a large fraction of the mass into a very small volume. At Harbor Ridge our Stage 1 sustained above ninety percent mass reduction into the foamate for the life of the pilot, and it did so even after the influent shifted on us in May 2021, which told me something valuable about its robustness.

Where it excels: high-concentration source-zone water, AFFF-impacted groundwater, and any situation where you want to shrink the volume before an expensive polish step. It uses essentially no consumable media, which is a real operating advantage.

Where it struggles: short-chain compounds, which are less surface-active and simply do not partition to foam as efficiently — you will still need a polish step for them. Cold influent, which changes foam stability. High iron and suspended solids, which foul. And any water with competing surfactants or heavy organic loading, where the foam carries the wrong things or collapses entirely — which is exactly why I told the team not to copy the Harbor Ridge train onto Beacon Hollow leachate.

The thing people forget: it does not destroy anything. You have just made a small volume of the worst water on the site, and now you own it.

---

### Q4. How do you design a pilot study? Give me the skeleton.

Six elements, and I will not sign a work plan missing any of them.

**One, the objective in one sentence,** stated as a decision the pilot informs — not "evaluate technology X," but "determine whether technology X should be carried into full-scale design."

**Two, pre-registered decision rules.** Written numeric criteria, agreed before any data exist, that determine what each outcome means. This is the single most important element and the one most often skipped.

**Three, influent characterization** at higher frequency than feels necessary, with a variability trigger that changes the sampling program automatically if the influent moves. Influent variability kills more pilots than technology failure does.

**Four, a sampling and QA/QC plan** with blanks at every event and a written consequence for a blank hit.

**Five, duration justified by a mechanism,** not by budget. If you need fifty percent breakthrough to model bed life, the pilot runs until you get there or you report that you did not. If the failure mode you fear develops slowly, a thirty-day trial may be structurally incapable of finding it — say that in writing as a residual risk you are accepting knowingly.

**Six, the off-ramp.** What happens if it fails, who decides, and on what date. A pilot that cannot fail is not a pilot, it is a demonstration.

---

### Q5. What is a pre-registered decision rule, mechanically?

It is an if-then statement with numbers, written into the work plan before data collection, and signed by the people who would otherwise be tempted to reinterpret it later.

Mechanically it has four parts. The metric — what exactly is measured, at what point, by what method. The threshold — a number, not an adjective. "Materially improved" is not a threshold; "at least ninety percent mass reduction" is. The sustain condition — over how many consecutive qualifying events, because one good week is noise. And the consequence — precisely what happens if the threshold is met and what happens if it is not.

Our Harbor Ridge Stage 3 rule is the example I teach: destruction efficiency of at least ninety-five percent, closed mass balance with measured rather than inferred fluoride, sustained across at least three qualifying runs, third-party witnessed, on both fresh and aged concentrate. When it came in at high-eighties, there was no argument to have. We invoked the criteria and stopped.

The purpose is not bureaucratic. It is that human beings are very good at constructing a story for data they have already seen. If you decide the threshold after you see the number, you will always find the number acceptable. Writing it first is the only defense, and it also protects you with regulators — nobody can accuse you of moving goalposts you published in advance.

---

### Q6. How do you interpret a breakthrough curve?

Slowly, and with suspicion of extrapolation.

The curve is effluent concentration over bed volumes treated. What you want from it is capacity at your compliance concentration and the shape of the approach to it. The shape matters more than most people appreciate: a sharp front suggests favorable mass transfer and a well-behaved bed, while a long, sloping, early tail usually means either channeling, competition from background organics, or a compound mix where the short-chain fraction is running ahead of the bulk.

My hard rule is that you do not model bed life from an early-breakthrough fragment. At Harbor Ridge our Stage 2 rule required characterizing to at least fifty percent breakthrough before we would model bed life, and if we could not get there in the pilot duration, we were obligated to say "we do not know yet" rather than extrapolate from twenty percent. Extrapolating a curve from its toe is how you buy a media contract at half the true consumption rate.

Also: plot compound by compound, never just total PFAS. A total-PFAS curve looks flat and lovely while your short-chain compounds are already through the bed. Aggregation hides the failure. I have seen a vendor present a beautiful blended curve for a bed that was, for the compound that actually drove compliance, fully exhausted.

And record everything about the operating conditions. A breakthrough curve without empty-bed contact time, flux, temperature, and influent water quality alongside it is an anecdote.

---

### Q7. What sampling QA/QC controls do you consider non-negotiable for PFAS work?

Field blanks and equipment blanks at every sampling event. Trip blanks in every cooler. A written materials-exclusion list covering the entire sampling train — tubing, bailers, tape, sample containers, personal care products and clothing treatments on field staff, anything fluoropolymer. Documented field decontamination sequence. Chain of custody with no gaps. Laboratory method and reporting limits appropriate to the criteria you are being judged against, confirmed before mobilization rather than discovered afterward.

And the consequence, which is the part people leave out: one detection above the reporting limit in an associated blank invalidates the sampling event. We resample. We do not average it in, footnote it, or "consider it qualitatively in interpretation."

The reason for the severity is the analytical scale. We are measuring at parts per trillion. At that level, the contamination pathway can be a sandwich wrapper, a rain jacket, or a length of the wrong tubing. There is no way to reason your way to which results are still valid once a blank hits, because the contamination is not uniform and you cannot subtract it honestly.

This is not theoretical for me. At Cedarbrook in 2013 we lost an entire quarterly round — about ninety thousand dollars of a client's money and six weeks of field time — because a cross-contamination pathway got into the sampling train and blanks were being collected "as appropriate." That phrase is now banned in my work plans. One bad blank invalidates a season of work if you let it slide.

---

### Q8. How do you set data quality objectives?

Backward from the decision. The question is never "what data would be nice," it is "what decision am I making, what would change that decision, and what data precision does that require."

Concretely: if the compliance criterion is a concentration at a discharge point, my reporting limits must be low enough to demonstrate compliance with margin, my sampling frequency must be able to detect the variability that would change my conclusion, and my spatial coverage must be sufficient that no plausible alternative interpretation survives. If I am modeling bed life, I need enough points on the rising limb of the breakthrough curve to define a slope, not two points and optimism.

Then I write down the tolerances explicitly: acceptable precision, acceptable completeness, what constitutes a rejected result, and how many rejected results invalidate a conclusion. And I write down what I will do if I do not achieve them, because "we will collect more data" is not a plan if the budget is spent.

The failure mode I watch for is DQOs written after the sampling program is designed, as a document to satisfy a reviewer. That is backwards and produces programs that are simultaneously overspending on some analytes and structurally unable to answer the actual question. When I review a junior engineer's QAPP, I ask them to tell me the decision first. If they cannot state it in one sentence, the DQOs are decorative.

---

### Q9. What is your technology readiness framework?

We call it Technology Readiness and Site Fit — TRSF — and it has two axes because a technology can be mature in general and completely wrong for your site.

The readiness axis grades evidence, not enthusiasm, and asks five questions: where has it run, at what scale, on what matrix, for how long, and who measured the results. The last one carries the most weight. My evidence ladder, in descending order, is: independent peer-reviewed work; third-party-witnessed field data with independent chain of custody; vendor field data; vendor bench data; and the brochure. Most novel technologies presented to us are at rung four presented as though they were rung one.

The site fit axis asks whether the demonstrated conditions resemble yours: influent chemistry including co-contaminants, temperature, flow, footprint, power, operator skill, permit path, and residuals. A technology validated on clean groundwater tells you very little about high-TOC leachate or salt-laden regenerant. PyroClear had genuinely credible chemistry and genuinely relevant field runs — on a matrix with a fraction of our chloride.

The output is not a score, it is a sentence: "this technology is at bench-plus-limited-field readiness, on a matrix meaningfully different from ours, and the specific unknown that would decide it is X." Then you either buy down X with a cheap test or you decline. Innovation without validation is risk.

---

### Q10. How do you build a cost-per-thousand-gallons estimate that will survive?

Include everything that recurs, over the duration that is actually plausible, and show the range rather than a point.

The components: capital amortized over a defensible life; media or consumables at the *real* consumption rate from your own breakthrough data, not the vendor's; energy; labor, including the loaded cost of the operator hours nobody counts; sampling and analysis, which on PFAS projects is a shockingly large line; residuals — spent media, foamate, regenerant, backwash sludge — including transport and disposal at facility pricing; and periodic capital replacement.

Two disciplines make estimates survive. First, use demonstrated throughput and demonstrated uptime, not nameplate. The PyroClear conversation is the canonical example: forty dollars per gallon at design capacity, ninety to a hundred and ten at demonstrated throughput, because fixed costs do not scale down. The second number is the one that belongs in the client memo. Second, run the estimate at the plausible duration, not the convenient one. A vendor's five-year illustration on a system that will run twenty years is not an error, it is a choice.

Then show sensitivity: what happens if media life is half what you assumed, if disposal pricing doubles, if the criterion tightens. The output of a good cost estimate is not a number, it is an understanding of which assumption the answer is most sensitive to. That is the assumption you go spend money to firm up.

---

### Q11. What are the main scale-up factors from pilot to full scale?

Hydraulics, time, variability, and people.

**Hydraulics.** Bench and small pilot columns have wall effects, short bed depths, and idealized flow distribution. Full-scale vessels channel. Contact time on paper is not contact time in practice unless flow distribution is designed and verified.

**Time.** A ninety-day pilot cannot demonstrate a fouling or degradation mechanism with a two-year time constant. This is the most common structural failure in pilot-based scale-up, and the honest response is not to pretend otherwise but to write it down as a residual risk and design in the ability to respond — spare capacity, access for cleaning, monitoring that would detect the slope early.

**Variability.** Pilots run on the influent that existed during the pilot. Full scale runs on seasonal extremes, wet years, changed pumping, and — if your CSM was incomplete — a second source zone. Design to the range, and instrument for the surprise.

**People.** A pilot is operated by engineers who care intensely for ninety days. Full scale is operated by a technician with eleven other responsibilities. If your process needs daily judgment calls to hold performance, it will not hold performance. Operator burden is a design parameter, and I ask about it in every vendor evaluation: skilled chemist or trained technician, and what happens at 2 a.m. on a Sunday when it upsets.

Also cost structure inverts: what was a rounding error at pilot scale — residuals disposal, for instance — often becomes the dominant line item at full scale.

---

### Q12. How do you handle co-contaminants and fouling?

Assume they will govern, until proven otherwise. On real sites, the PFAS chemistry is rarely what makes a treatment system difficult; iron, manganese, total organic carbon, hardness, solids, and biology are.

The Norwood Falls program is my teaching case. The client was watching carbon foul out in half its expected life and was ready to buy a bigger vessel. Bigger vessel was not a fix, because the problem was not capacity, it was influent iron, manganese, and TOC loading the media with things it was never meant to hold. The fix was pre-treatment — oxidation-filtration ahead of the adsorbers — and the analysis that mattered was lifecycle cost per thousand gallons including the backwash sludge disposal stream that the pre-treatment itself creates.

That is the general pattern: fouling is solved upstream, and the upstream solution generates its own residual that must be priced honestly. Every pre-treatment option has a waste stream, and I have watched teams compare pre-treatment options while ignoring the disposal classification of what comes out.

Practically: full influent characterization before technology selection, seasonal if the site has seasonality, and specifically the parameters nobody orders — iron speciation, manganese, TOC, alkalinity, hardness, chloride, sulfate, solids. Chloride in particular, if there is any chance a downstream thermal or oxidative process is in the design. Harbor Ridge taught me that at some expense.

---

### Q13. What do you look for in a mass balance?

That it is measured, and that it closes.

A destruction efficiency percentage tells you what happened to the parent compounds you measured. It does not tell you where the fluorine went, whether you generated shorter-chain transformation products you did not analyze for, or whether the mass simply moved to a phase you did not sample — sorbed to reactor internals, partitioned into an off-gas, deposited in a residual.

So I want the four numbers: mass in, mass out in the treated stream, mass accounted for in every residual, and the fate of the fluorine. If mineralization is claimed, I want fluoride measured in the effluent, not calculated stoichiometrically from an assumed speciation profile. That distinction was the crux of the PyroClear evaluation. They had a mass balance slide, but the closure was partly modeled — and when we required direct fluoride measurement in the side-stream trial, closure ranged from seventy-one to eighty-eight percent. That does not close.

Why I am rigid about it: without closure, you cannot distinguish destruction from transfer, and transfer is a liability that shows up later somewhere you were not looking. Also, analytical methods that target a defined compound list are blind to whatever you did not put on the list, and partial transformation is precisely the failure mode where parent compounds disappear and something else appears.

If a vendor will not give you a mass balance, you do not have data. You have a testimonial.

---

### Q14. How do you sample a concentrated stream like foamate or spent regenerant?

Carefully, and with the expectation that your normal groundwater procedures will fail you.

Three differences drive everything. First, concentration range: you are jumping several orders of magnitude, so dilution error and carryover become dominant sources of uncertainty. Dedicated equipment for concentrate streams, never shared with low-level sampling, and if it is shared, you sample low-to-high and you prove it with equipment blanks. Second, matrix: high surfactant content means foaming in the sample container, wall sorption, and heterogeneity — the sample you pull off the top of a foamate tank is not the sample from the bottom. Third, instability: concentrate ages. Solids settle, films form, and composition changes on the shelf.

Practical rules I hold to. Composite or depth-integrated sampling on any storage vessel, never a grab off the surface. Time-stamped sampling relative to when the stream was generated, because "aged two weeks" is a real variable and we made it an explicit test condition in the Harbor Ridge Stage 3 trial for exactly this reason. Separate laboratory instructions covering dilution, because the lab will otherwise carry your concentrate into their low-level run sequence and contaminate your own project's groundwater samples. I have seen that happen.

And require the analytical lab to tell you what dilution they ran and what that does to their effective reporting limit. A destruction efficiency computed against a diluted effluent measurement at an elevated reporting limit can hide a great deal.

---

### Q15. What is the difference between compliance-driven and mass-driven remediation objectives?

They are different jobs and they select different technologies, and confusing them is the most common and most expensive mistake in this field.

A compliance objective is a concentration at a defined point of compliance, at a defined frequency, for a defined period. It rewards reliability and polish capability. It tolerates leaving mass in the ground indefinitely, provided the point of compliance stays compliant. Its economics are dominated by O&M duration.

A mass objective is about removing quantity from a source zone, usually to shorten the duration of a long-tail liability or to reduce flux to a receptor. It rewards aggressive front-end technologies and tolerates effluent that is not itself compliance-grade, because a polish step will follow. Its economics are dominated by mass-transfer limitations and capital.

At Harbor Ridge, the very first question I asked Ray Sandoval was which one he had, and he said compliance — the state was asking about the discharge point. That answer changed the pilot. Had it been a mass objective, we would have designed around source-zone extraction efficiency and cared far less about polishing to a criterion.

The reason this matters for a practice: clients often cannot answer the question, and the honest reason is that their objective is really a third thing — liability closure, or a transaction date, or public confidence. Those are legitimate objectives, but a technology chosen for a mass problem will not deliver a public-confidence outcome, and vice versa. Gate 1 exists because most bad decisions are made there.

---

### Q16. How do you evaluate a regenerable versus single-use media decision?

The trade is capital and complexity against consumable cost and residual volume, and the tipping point is almost always driven by loading rate and disposal cost, not by media price.

Single-use is simple: media loads, you swap the vessel, the spent media leaves the site as a solid waste with a defined disposal path, and the operator needs no chemistry skills. Its cost scales linearly with mass loading. If your influent concentration is low and your flows are modest, it is often unbeatable, and I will say so even though it is a boring recommendation.

Regenerable systems reduce media consumption dramatically at higher loadings, but they introduce a regeneration process — chemicals on site, an operator competency requirement, permitting exposure — and they generate a spent regenerant stream that is concentrated, frequently salt-laden, and expensive to manage. That stream is the hidden cost. At Harbor Ridge it was also the reason the destruction step failed, because chloride loading in the regenerant was what fouled the reactor.

So the arithmetic I run is total annualized cost including regenerant management at real disposal pricing, at three loading scenarios, over the plausible system life. And then a non-economic check: can this client's operations organization actually run this? A polymer plant with chemical operators, yes. A village public works department with two people and a snowplow schedule, no — and I have talked a municipality out of a regenerable system for exactly that reason.

---

### Q17. What does a defensible conceptual site model contain?

Enough to predict, not merely to describe.

Concretely: the release history — what was used, where, when, and how much, to the extent it can be reconstructed; the source architecture, including whether there is one source or several and whether mass is still present in a form that will keep feeding the plume; the hydrostratigraphy, with the units that actually transmit water identified rather than a generic layer cake; the flow field including vertical gradients, which people skip and then are surprised by; the plume geometry in three dimensions with a defensible interpretation of the data gaps; the receptors and the exposure pathways; and the geochemistry that governs both transport and treatment.

The test for defensibility is predictive: if the CSM is right, what should we see at the next monitoring round? A CSM that cannot generate a falsifiable expectation is a description, not a model.

At the Harbor Ridge design workshop, Elena Vasquez rated our CSM confidence at six out of ten and told me she suspected a second contributing source near the old truck decon apron. That was an inconvenient thing to say in that room, and it was the most valuable contribution of the meeting — we built a mid-pilot checkpoint and an influent variability trigger around it, and fourteen months later the trigger fired exactly as designed. You cannot treat your way out of a bad CSM, but you can design a program that expects to be wrong in a specific way.

---

### Q18. How do you decide pilot duration?

By the mechanism you are trying to observe, then reconciled against budget openly rather than silently.

I ask: what is the slowest process that could determine the outcome? If it is media breakthrough, duration is set by the bed volumes needed to reach the point on the curve you need — usually fifty percent breakthrough before I will model bed life. If it is fouling, duration is set by how long fouling takes to express, which you often do not know, and that uncertainty must be stated rather than assumed away. If it is influent variability, duration must span the variability, which may mean seasons.

Then the honest part. Very often the answer is "the mechanism needs eighteen months and the client has ninety days." At that point you do not quietly shorten the pilot and present the results as though they resolved the question. You write down, in the work plan, that the trial duration is structurally incapable of detecting a slowly developing failure mode, and that this is a residual risk being accepted knowingly. Priya raised exactly this on the PyroClear trial — thirty to forty-five days might not reveal slow chloride fouling — and I told her to write it into the plan as an accepted risk. As it happened, the fouling expressed fast enough to see.

We cannot pilot forever. At some point you make the best decision with the data you can afford. The difference between an honest program and a dishonest one is whether the limitation is written down.

---

### Q19. What monitoring instrumentation would you insist on in a full-scale PFAS treatment system?

Instrument for the failure modes, not for the report.

Continuous: flow, totalized volume, differential pressure across every vessel and filter, temperature, and any pre-treatment process parameter that would drift — oxidant dose, pH, filter headloss. Differential pressure trend is the earliest and cheapest indicator of fouling you will ever get; at Harbor Ridge the vendor's own differential pressure logs showed the fouling slope months before the destruction efficiency data made it undeniable, which is why I required daily logging and weekly transmittal in the trial terms.

Sampling points: dedicated, permanent, properly designed sample taps between every unit operation, including one that lets you see the lag vessel independently in a lead-lag configuration. Retrofit sample ports are always in the wrong place, and I have paid for that mistake.

Automated: high-level and leak detection, interlocks that fail safe, and alarming that reaches an actual human overnight.

What I do not recommend: over-instrumenting with online surrogate analyzers that nobody trusts or maintains. A poorly maintained online instrument creates a data record that will be used against you and believed by no one. Better to have four robust measurements that are trended and reviewed by a person than twenty that scroll past unread.

And one process requirement that is not instrumentation: someone must actually look at the trends monthly and write two sentences about them. Data nobody reviews is not monitoring, it is storage.

---

### Q20. How do you approach residuals management planning?

As a first-class design problem, in parallel with the water-side design, never after it.

The questions in order: what streams are generated and at what volume and concentration; what is their waste classification under the applicable framework; which facilities will actually accept them, confirmed by a waste profile approval and not by a phone call; what does acceptance cost today and how exposed is that price over the system life; what is the transport logistics and the liability associated with it; and what happens if the accepting facility stops accepting.

That last question is the one people skip and it is the one that has bitten programs hardest. A residuals pathway that depends on a single facility's continued acceptance policy is a single point of failure on a twenty-year system. I want at least two qualified pathways, or a written acknowledgment of the concentration risk.

At Harbor Ridge, when the destruction step failed, the pathway became on-site regeneration plus off-site transport and disposal to a permitted facility, and that shift moved lifecycle cost roughly eighteen to twenty-four percent above the 2020 concept — entirely in O&M. I gave Ray that band unpolished, with the honest explanation that twenty-year disposal pricing is genuinely uncertain.

The design counter-move is volume. Every percentage point of concentrate volume reduction multiplies directly against the disposal cost. That is why fractionation efficiency optimization is worth real engineering attention even when the effluent already meets criteria.

---

### Q21. What are the archetypes of PFAS sites you have worked, and how do they differ?

Four archetypes, and knowing which one you are on tells you most of what to expect.

**Airports and fire-training areas.** Discrete AFFF release points, often decades of repeated use in the same location, high source-zone concentrations, and a strong precursor component. Operationally complicated because the client is still running an airfield. Cedarbrook is my long example, and the AFFF transition work — inventory, replacement, rinsate management — is as much of the job as the groundwater.

**Military installations.** Similar release history, but the governing dynamics are programmatic: funding cycles, approval chains, and schedule float measured in seasons. Harbor Ridge taught me to build paperwork time into the schedule as a real line, not an optimism adjustment.

**Manufacturing.** Norwood Falls is the type. Process-related releases, plus the co-contaminant burden that comes with an industrial site — iron, TOC, solvents, whatever else the site did for sixty years. The treatment problem is usually a fouling problem wearing a PFAS costume. Also, the plant is operating, so downtime windows govern construction.

**Municipal water supply.** Lindenmere. Comparatively simple chemistry, comparatively easy treatment, and by far the hardest human problem — a public that is frightened, a board meeting, a newspaper, and an operator with two staff. The engineering is a small part of the assignment.

Landfill leachate is arguably a fifth, and it is its own animal entirely: high TOC, high ammonia, seasonal swings, and a matrix in which most published PFAS treatment performance simply does not transfer.

---

### Q22. How do you validate vendor performance claims analytically?

Independent sampling, independent laboratory, compound-specific reporting, and a mass balance. Those four, and I have never regretted insisting on all four.

Independent sampling means someone other than the vendor's staff pulls the samples under their own chain of custody. Not because vendors cheat — mostly they do not — but because sampling technique is where unintentional bias lives, and because a result nobody outside the vendor touched is not verifiable at all. At Harbor Ridge, Cascade Analytical Labs pulled all influent and effluent under their own custody, and the vendor's internal results were reported alongside as supplementary data.

Compound-specific means the results are reported analyte by analyte, never as a blended removal percentage. Aggregated claims are the single most reliable red flag in this business. NovaSorb's ninety-six percent was a blend that hid short-chain performance in the fifties. BrightWell, seven years later, brought us the same structure — ninety-eight percent removal "across the full range of chain lengths," aggregated. It is the same trick each time, and it is usually not even deliberate; it is what happens when a chemist reports the number that looks like progress.

Mass balance means measured, not modeled. And matrix relevance is the fifth thing I check even though it is not analytical: a validated result on a matrix unlike yours is a fact about their site, not yours.

---

### Q23. What is your approach to bench-scale treatability testing?

Cheap, fast, early, and designed to kill options rather than to confirm the one you like.

The purpose of bench work is screening. It is very good at telling you that something will not work — foam will not form in this liquor, this resin has no capacity in this matrix, this oxidant is consumed by background organics before it touches your target. It is very poor at telling you what full scale will cost, and every misuse of bench data I have seen comes from treating a favorable bench result as a performance projection.

Design rules: use real site water, from the point in the system you will actually treat, not synthetic. Run the matrix you will face at the worst time of year if you can get it. Include a competitive-loading condition rather than only clean-condition isotherms. Test more than one option in parallel so the comparison is internally controlled. And define beforehand what result eliminates an option, because a bench program without elimination criteria will produce three "promising" options and no decision.

For Beacon Hollow I insisted on a bench treatability program before any technology selection, precisely because I expected it to eliminate at least one option we thought was viable. That is a successful bench program, not a disappointing one.

What bench work is worth: typically a small fraction of a pilot, which is itself a small fraction of a full-scale mistake. The sequence bench → pilot → full scale exists because each step buys down the uncertainty that makes the next step expensive.

---

### Q24. How should a treatment system be designed for regulatory criteria that may tighten?

Design for the cheapest path to a tighter number rather than for the current number. That is the whole principle, and I arrived at it by getting it wrong.

In practice: build the hydraulic capacity, footprint, electrical provision, and tie-in points for an additional polish step, but do not install the polish step. Preserve space in the building. Size the manifold for a second train. These provisions are cheap now — often single-digit percentages of capital — and they convert a twelve-to-eighteen month redesign-permit-construct cycle into a six-to-eight week retrofit. That conversion is the entire value.

Second, make the sensitivity explicit in the design memo. Every treatment design we produce now carries a table showing performance and cost at the current criterion, a moderately tighter one, and an aggressively tighter one, with the decisions that flip between them. That table lets the client make an informed bet rather than inherit mine.

Third, write the trigger down in the capital plan while nobody is under pressure: if effluent reaches a defined fraction of the criterion, or the criterion is revised below a defined value, the additional capacity is funded automatically without re-litigation. I put exactly that condition on the Cedarbrook value-engineering decision.

What I no longer do is predict timing. I told a client in 2022 that I did not expect criteria movement before 2026 and was wrong by two years, and that error cost real capital. Direction of travel and sensitivity, yes. Dates, never.

---

### Q25. What do you tell people about short-chain versus long-chain compounds?

That the short-chain compounds are where your remedy fails, and that almost every performance claim you will read is dominated by long-chain behavior.

The physical reason is straightforward: shorter perfluoroalkyl chains are more water-soluble, less surface-active, and less strongly sorbed. So they travel farther and faster in the subsurface, they partition less efficiently to foam, they break through sorption media much earlier, and on carbon they can be displaced by longer-chain compounds arriving later — meaning effluent concentrations can exceed influent for a period, which is deeply counterintuitive to anyone watching the plant.

The practical consequences: your plume is bigger than your long-chain data suggest; your bed life is governed by the short-chain compound that drives compliance, not by the total-PFAS curve; and any technology evaluated on a long-chain-dominant matrix has not been tested against your hardest problem.

Then there is the precursor issue. A fraction of the mass at AFFF sites is precursor compounds that transform over time into terminal compounds, meaning the mass you measure today is not the mass you will manage in ten years. Any treatment designed only for what the current analyte list shows is designed for a moving target.

So the rule I give juniors: always look at the compound-specific data, always ask what the short-chain performance is specifically, and treat any blended removal percentage as a question rather than an answer. Aggregation hides the failure — and it hid it at NovaSorb in 2019 and at BrightWell in 2026, seven years apart, in the same shape.
