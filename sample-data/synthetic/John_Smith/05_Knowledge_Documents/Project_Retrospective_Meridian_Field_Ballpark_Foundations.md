# Project Retrospective: Meridian Field Ballpark Foundations

**Author:** John Smith, PE, GE, with Raj Patel, PE
**Date:** June 2026
**Prepared as part of the Langan knowledge capture program**

**SYNTHETIC / FICTIONAL DOCUMENT** — invented for the NJIT Knowledge Factory capstone corpus.

---

## Header Block

| Field | Detail |
|---|---|
| Project | Meridian Field Ballpark (Harbor Kings), 42,000 seats, ~1.15M SF |
| Client | Pacific Crown Sports & Entertainment |
| Location | Los Angeles harbor district, 18-acre site, former rail yard and partially filled tidal flat |
| Dates | Investigation and VE: 2019–2020. Construction: February 2021 – December 2021 (foundations). Opening day: April 2024. |
| Langan team | John Smith (lead, foundation strategy), Raj Patel (senior project engineer, verification program and QA), Emily Chen (staff engineer, field instrumentation), Tom Brennan (deep foundation installation and load testing), Dr. Alan Whitfield (seismic and site response), Kevin O'Rourke (field operations, drilling and instrumentation), Nancy Wu (independent internal QA reviewer) |
| Key external parties | Gail Thornton and Marcus Webb (Pacific Crown Sports & Entertainment, owner); Danny Rossi and Luis Ortega (Vantage Construction Group, CM/GC); Ben Halloran (Kirkwood Hale Structural Engineers, EOR); Dana Kim (Arroyo Vega Architects); Frank Marchetti (Trident Foundations, deep foundation contractor); Carla Benitez (Terrafirm Ground Solutions, ground improvement contractor); Ed Nakamura (Halstead Advisory Group, owner's rep); Dr. Susan Kealoha (independent peer reviewer) |
| John's role | Foundation value-engineering lead; owned the technical position, the client relationship, and the sign-off on the alternative design |

---

## Executive Summary

The headline is simple to say and took two years to earn: we took a $78.5 million baseline foundation package down to a $31.4 million award — $47.1 million in direct savings, plus roughly $3 million in schedule-related general conditions credit from pulling four months out of the foundation duration. We spent about $1.6 million proving the alternative would work before anyone poured concrete, and had one bad month in construction that cost $1.9 million in a change order. Net of everything, the project delivered close to $50 million in savings people actually banked, on schedule, opening on time in April 2024.

None of that happened because of a clever idea in a conference room. It happened because we zoned the site by load and tolerance instead of accepting a single worst-case foundation for the whole footprint, we spent real money proving the zoning was correct before betting the project on it, and we survived one honestly bad month without losing the client's confidence. This retrospective is my attempt, with Raj, to write down what actually happened — including the uncomfortable parts — so the next person who inherits a site like this doesn't have to relearn it from a cold start. I know this is the signature story of my career, and that makes me a biased narrator; the companion document, *Known Mistakes and Failure Analysis*, covers the August 2021 obstruction event and other failures in more unflinching detail than fits here.

---

## Project Context and the Owner's Business Drivers

Pacific Crown Sports & Entertainment was building a new ballpark for the Harbor Kings on an 18-acre harbor district site, with an opening day locked to the 2024 season by broadcast contracts, sponsorship commitments, and a stadium financing structure that depended on gate revenue starting on a specific date. This was not a "we'll open when it's ready" project. Gail Thornton, SVP Development, told me in the first month: "Every month we're late is a month of debt service with no ticket revenue and a very public excuse we don't want to give." That's a business driver, not an engineering constraint, but it shaped every decision I made.

The site itself was politically sensitive. The harbor district had a long industrial history, a vocal community process around waterfront redevelopment, and a public agency co-investment that came with its own oversight. A construction failure, a schedule blowout, or — worse — a visible foundation problem discovered mid-build would have been a headline, not just a change order. That mattered because it shaped how conservative the baseline design was, and how much verification the owner's team demanded before they'd let us deviate from it.

The financing structure also mattered technically. Pacific Crown had committed to a construction loan with draw schedules tied to milestones, and the foundation package was the first major one. A four-month schedule change on foundations wasn't just an engineering win — it moved the whole project's cash flow forward, which is part of why Gail Thornton fought for the alternative internally once she believed in it.

## Site History and Subsurface Conditions

The site is a former rail yard and partially filled tidal flat. That history is not a footnote — it's the reason the geotechnical problem existed at all. Historical research (Sanborn maps, historical aerials, harbor authority fill records) told us the site had been filled in stages from the early 1900s through the 1960s using whatever was available: rail ballast, demolition rubble, timber trestle debris, and local slag. That research also flagged old rail alignments and structures whose foundations were never removed — information that turned out to matter enormously in August 2021, and which I discuss at length in the failure analysis document.

The subsurface profile, confirmed by our investigation program:

- **8 to 22 feet of undocumented fill** — rail ballast, rubble, timber debris, local slag, highly variable in composition and density across the site.
- **15 to 40 feet of soft to medium-stiff bay clay**, interbedded with loose silty sand.
- **Dense sand and stiff clay of the Lakewood-equivalent formation** below approximately 70 feet.
- **Groundwater 6 to 11 feet below grade**, tidally influenced — it moves with the tide, which matters for dissipation testing and for construction dewatering planning.
- **Site Class D/E boundary**, MCE_R PGA of 0.62g.
- **A liquefiable loose silty sand layer from about 12 to 28 feet**, with free-field lateral spread toward the channel estimated at up to 2.5 feet before mitigation.

The investigation program was scoped for both the baseline design and the alternative we hoped to develop: 34 borings, 22 CPTs with dissipation tests to characterize consolidation and pore pressure behavior in the bay clay, and downhole shear wave velocity testing for site response and liquefaction analysis. We phased it — an initial program supporting the baseline design and permitting, and a second, denser round in the zones where we suspected ground improvement would be viable, plus the channel-side edge needing lateral spread mitigation. Total investigation cost across both phases was part of the roughly $1.6 million we ultimately spent proving the alternative — because "buy data before you buy concrete" is a rule I preach, and this project is the proof.

## The Baseline Design and Why It Was the Default

The baseline design, developed by Kirkwood Hale as structural EOR working from a conventional geotechnical recommendation, was site-wide driven precast concrete piles — 16-inch square, averaging 95 feet long, roughly 4,800 piles across the footprint. Estimated cost: $78.5 million. Estimated foundation duration: 14 months. It also came with vibration and noise exposure to adjacent occupied structures across the harbor district boundary, and a pile order that would take 40 weeks to deliver — a real schedule risk in its own right.

I want to be fair to that baseline, because it's easy to make it sound lazy in hindsight. It wasn't. A uniform driven-pile solution is defensible everywhere on this site: it handles the liquefiable layer, reaches competent bearing below the soft clay, and doesn't require anyone to trust a ground improvement technique most structural engineers haven't designed around before. It's the answer you get when you treat 100% of an 18-acre footprint as if it had the load and tolerance of its most demanding column line.

That's also exactly the dynamic I mean when I say "nobody ever got fired for driving a pile — but somebody paid for it." The EOR's incentive is to deliver a design the structural team can stamp with confidence and defend in front of a peer reviewer. The CM's incentive, at that stage, is to get a biddable, well-precedented scope into GMP conversations without introducing performance risk they'll own if it goes wrong. Neither incentive rewards someone spending nine months proving a cheaper answer might work. That's a gap only the owner's geotechnical advisor is positioned to close, and only if the owner is willing to pay for the investigation to close it.

## How the Opportunity Was Spotted: The Zoning Insight

The insight wasn't exotic. It was this: a ballpark is not one structure with one load. It's five or six structures stitched together, with wildly different loads and wildly different settlement tolerances, sharing a single site-wide foundation type only because that's the default assumption, not because the loads demand it.

We built a zone-by-zone table of load and tolerance across the footprint. This table, more than any single calculation, is what sold the alternative — it made the opportunity visible to non-geotechnical people in the room.

| Zone | Approx. % of footprint | Typical load intensity | Settlement tolerance | Foundation approach selected |
|---|---|---|---|---|
| Seating bowl, lower deck | ~45% | Low–moderate, distributed | Generous (mat/spread footing tolerant) | Rigid inclusions + mat/spread footings |
| Concourse | ~25% | Low, distributed | Generous | Rigid inclusions + spread footings |
| Back-of-house (service, storage, MEP) | ~15% | Low–moderate | Generous | Rigid inclusions + spread footings |
| Upper-deck raker columns | ~4% | High, concentrated | Tight (structural compatibility with steel raker system) | Drilled displacement piles |
| Roof canopy masts | ~3% | Very high, concentrated | Tight | Drilled displacement piles |
| Light towers | ~2% | High, concentrated, tall lever arm | Tight (differential-sensitive) | Drilled displacement piles |
| Scoreboard | ~1% | High, concentrated | Tight | Drilled displacement piles |
| Event-level transfer girders | ~5% | Very high, concentrated | Tight (structural compatibility) | Drilled displacement piles |

Roughly 85% of the footprint — the seating bowl lower deck, concourse, and back-of-house — carries modest, distributed loads with generous settlement tolerances. Only about 15%, concentrated in specific structural elements, actually needs the capacity and tolerance control that justifies deep foundations everywhere. That's the whole idea; everything else follows from it.

## The Alternative Developed

Once the zoning was clear, the alternative design assembled itself out of standard techniques applied in the right places, plus two mitigation elements the site's seismic hazard demanded regardless of foundation type.

**Rigid inclusions (controlled modulus columns)** across roughly 11 acres — approximately 9,700 elements, 16-inch diameter, 30 to 45 feet long, supporting mat and spread footings for the seating bowl lower deck, concourse, and back-of-house. Rigid inclusions work by stiffening a load-transfer platform above them; they reduce settlement without carrying the full load to depth the way a pile does, which is exactly the right tool when the tolerance is generous and the load is distributed. They install faster than driven piles, with much lower vibration and noise, which mattered for the adjacent occupied structures.

**Targeted deep foundations retained** for the concentrated-load elements: upper-deck raker columns, roof canopy masts, light towers, the scoreboard, and event-level transfer girders. We used 1,240 drilled displacement piles, 18 to 24 inch diameter, 65 to 85 feet long — a fraction of the baseline's 4,800 driven piles, reserved for the places where tight tolerance and high concentrated load actually demanded deep foundation performance.

**Lightweight cellular concrete fill** for the grade raise at the west concourse and service ramps. This controlled the added load imposed on the bay clay in an area where we were raising grade to meet flood elevation requirements — a case where the "load" driving settlement risk was literally the fill itself, and the cheapest fix was to make the fill lighter rather than improve the ground under it.

**Staged surcharge with wick drains** over the outfield service yard, timed to run during an already-scheduled five-month demolition and abatement window. This is the kind of move that only works if you find it early: the schedule float already existed for another reason, so pre-loading the soft clay to accelerate consolidation cost us almost nothing in float, only material and monitoring.

**Deep soil mixing lateral-spread buttress** along the channel-side western edge. This wasn't a savings play — it was seismic mitigation regardless of foundation approach. The liquefiable silty sand layer produced an estimated free-field lateral spread of up to 2.5 feet toward the channel; the buttress panels cut that to under 3 inches, needed regardless of which foundation scheme we used elsewhere.

| Element | Baseline design | Alternative design | Basis for savings |
|---|---|---|---|
| Site-wide foundations | 4,800 driven precast piles, 16 in sq, avg. 95 ft | 9,700 rigid inclusions (16 in dia., 30–45 ft) over ~85% of footprint | Distributed load, generous tolerance doesn't need deep foundations |
| Concentrated-load elements | Included in the 4,800-pile count | 1,240 drilled displacement piles, 18–24 in, 65–85 ft | Deep foundations retained only where load/tolerance demands it |
| Grade raise (west concourse/ramps) | Standard fill, added load to clay | Cellular concrete lightweight fill | Reduces settlement-driving load at the source |
| Outfield service yard | No pre-treatment | Staged surcharge + wick drains during existing demo window | Consolidation accelerated using float that already existed |
| Channel-side lateral spread | Addressed via pile capacity/ductility | Deep soil mixing buttress, 2.5 ft to <3 in lateral spread | Seismic mitigation independent of foundation type, needed either way |
| Foundation duration | 14 months | ~10 months | Faster installation (rigid inclusions), fewer total deep elements |
| Estimated/awarded cost | $78.5M | $31.4M | Net savings $47.1M direct + ~$3M schedule credit |

## Selling It

Having the idea is the easy part. Selling a $47 million deviation from a stamped baseline design, on a politically visible harbor-district ballpark, with a hard opening date, is a different job entirely.

We brought the alternative to a formal VE workshop in January 2020. I walked in expecting technical skepticism and got it immediately from Ben Halloran, the structural EOR. His objection was specific and correct: mixing a settlement-tolerant ground-improvement system under most of the structure with rigid deep foundations under the concentrated-load elements creates a settlement-compatibility problem at every interface between the two systems. If the mat under the seating bowl settles half an inch and the pile-supported raker column next to it settles a tenth of an inch, that differential shows up as real distress in the structural connection. Ben's objection wasn't resistance — it was the right engineering question, and it drove the differential settlement criterion (1/480 over 30 feet) that became the actual performance target, not just an average number. We spent three weeks running interface-specific settlement compatibility checks at every transition zone before Ben would sign off.

Frank Marchetti at Trident Foundations, the deep foundation contractor who had the baseline pile scope essentially assumed into their preconstruction pricing, pushed back hard and commercially — a $47 million reduction in foundation scope is a direct hit to a contractor's backlog and fee. I don't fault him; it meant our numbers had to be airtight, because a contractor with a financial interest in the baseline design will find every soft spot in an alternative if there is one.

Gail Thornton's team raised schedule and risk concerns — not "is this cheaper" but "what happens if it doesn't work, and when do we find out." Ed Nakamura, as owner's rep, scrutinized the verification plan line by line and, correctly, wouldn't let the owner rely on our word alone.

The condition that actually unlocked approval was independent peer review. Dr. Susan Kealoha reviewed the concept for the owner's panel and imposed two conditions: first, a fully instrumented test section with load testing to verify rigid inclusion and drilled displacement pile performance before production installation began; second, a settlement-compatibility monitoring program during construction and for at least twelve months post-construction, with a defined trigger and remediation plan if measured settlement exceeded predicted values. Both became core to the verification program below, and both were, in retrospect, exactly right.

## The Verification Program

We ran an instrumented test section from May through July 2020, before committing to production installation. It included:

- Two static load tests to 250% of design load on rigid inclusions.
- One bi-directional load test on a drilled displacement pile.
- 46 settlement plates across the test section.
- 12 vibrating-wire piezometers to track pore pressure dissipation in the bay clay.
- Inclinometers along the buttress line to verify lateral spread mitigation performance independent of the vertical settlement question.

The test section taught us something we didn't expect. The rigid inclusions performed better in bearing than our conservative design assumption — good news — but the load-transfer platform above them, the stiffened aggregate layer distributing load from the mat onto the inclusion heads, showed more differential response than our simplified model predicted, concentrated near platform edges close to the drilled displacement pile zones. That's exactly the interface Ben Halloran had flagged. The fix wasn't a redesign of the inclusions; it was a revised platform detail with extra reinforcement and a wider transition zone at every interface between rigid-inclusion-supported and pile-supported foundations. It cost some material and a few weeks of design time, but converted Ben's theoretical objection into a solved problem with test data behind it — which is what got the alternative through peer review and into the GMP.

## Construction

Foundation construction ran February 2021 through December 2021, close to the ten-month duration we'd projected against the baseline's fourteen. Production rates on the rigid inclusions ran ahead of the baseline pile-driving rate almost immediately — lower vibration and noise also meant fewer stoppages near the adjacent occupied structures, a real schedule risk in the baseline scheme.

QA was not lighter than a conventional deep foundation program — it was different and, in some ways, heavier. We ran 100% installation parameter recording on every rigid inclusion (depth, torque, grout pressure, as applicable), 3% verification load testing across production inclusions and piles, and weekly settlement monitoring that continued for 18 months after construction, per Dr. Kealoha's condition. Raj Patel owned this program day to day, and it is the least glamorous and most important part of why this project is a case study instead of a cautionary tale.

August 2021 was the bad month. Rigid inclusion production in the northeast quadrant hit buried rail-era foundations and timber piles our investigation program had not fully characterized there. It cost a three-week obstruction-clearing program and a $1.9 million change order. I cover the honest root cause — and what I'd do differently — in the companion failure analysis document. The short version: our historical research told us the risk existed; our boring spacing in that quadrant didn't have the density to characterize it, because we optimized investigation cost against the *average* obstruction risk across the site rather than the risk in that specific former rail alignment. We recovered with a defined obstruction-clearing protocol, additional probing ahead of production in remaining at-risk zones, and daily coordination with Luis Ortega's site team. Recovery held the overall schedule close to on-track, but it was not a comfortable three weeks, and I called Gail Thornton myself the day we confirmed what we'd hit — not the day the change order was priced.

## Measured Performance

The performance criteria were 1.5 inch total settlement and 1/480 differential over 30 feet. Predicted post-construction values were 0.9 inch total and 0.4 inch differential. Measured performance came in better than predicted at every monitoring interval.

| Monitoring interval | Predicted total settlement | Measured total settlement | Predicted differential | Measured differential |
|---|---|---|---|---|
| 6 months | 0.6 in | 0.5 in | 0.3 in | 0.2 in |
| 12 months | 0.8 in | 0.6 in | 0.35 in | 0.25 in |
| 18 months | 0.9 in | 0.7 in | 0.4 in | 0.3 in |

Measured maximum total settlement at 18 months was 0.7 inch against a 1.5 inch criterion. Measured maximum differential was 0.3 inch against a 1/480-over-30-ft criterion. The design was conservative relative to actual performance, which is the correct place to land on a first-of-its-kind-for-this-team hybrid system — I would rather explain "it performed better than predicted" than the alternative.

## Cost Accounting

| Scope element | Baseline estimate | Final awarded/actual | Notes |
|---|---|---|---|
| Site-wide rigid inclusions / drilled displacement piles | $78.5M (all driven piles) | $31.4M | Awarded foundation package cost |
| Additional investigation (34 borings, 22 CPTs, dissipation/shear wave testing, 2nd phase) | — | ~$0.6M | Part of the $1.6M verification total |
| Instrumented test section, load tests, instrumentation | — | ~$1.0M | Part of the $1.6M verification total |
| August 2021 obstruction change order | — | $1.9M | Northeast quadrant rail-era obstructions |
| **Net direct foundation savings** | | **$47.1M** | Awarded cost vs. baseline estimate |
| Schedule/general conditions credit | | ~$3.0M | 4-month shorter foundation duration |
| **Total reported savings** | | **~$50M** | As referenced in project communications |

In short: we spent about $1.6 million to prove we could save $47.1 million, then spent $1.9 million recovering from a miss we should have priced into that $1.6 million up front. Even with that miss included, the trade isn't close. But I don't want the win to erase the miss — both numbers are real, and both belong here.

## Risk Register (as tracked through design and construction)

| Risk | Likelihood (at VE stage) | Impact | Mitigation | Outcome |
|---|---|---|---|---|
| Settlement-compatibility failure at rigid-inclusion/pile interfaces | Medium | High (structural distress) | Test section, interface-specific monitoring, revised platform detail | Resolved in design; measured performance within criteria |
| Rigid inclusion underperformance vs. design assumption | Medium | High (would force fallback to piles) | 250% load tests in test section | Inclusions outperformed assumption |
| Buried obstructions from rail-yard history | Medium (known history, uneven investigation density) | High | Historical research, phased investigation | **Realized** — NE quadrant, August 2021, $1.9M change order |
| Liquefaction-driven lateral spread at channel edge | High (known hazard) | High (life-safety/structural) | Deep soil mixing buttress | Mitigated to <3 in from 2.5 ft free-field |
| Contractor market resistance to unfamiliar ground improvement scope | Medium | Medium (bid competition, pricing) | Early contractor engagement, transparent quantity-based estimating | Terrafirm and Trident both bid competitively |
| Owner confidence in unproven (for this team) hybrid system | Medium | High (could have killed the VE) | Independent peer review (Dr. Kealoha), test section, monitoring program | Approved with two conditions, both met |
| Schedule risk from verification program itself | Low–Medium | Medium | Ran test section in parallel with other design/permitting work | No net schedule loss; foundation duration still 4 months shorter |

## What Went Right, What Went Wrong, What I'd Do Differently

What went right: the zoning discipline. Treating the site as five or six problems instead of one was the entire idea, and it held up under adversarial review from a structural EOR, a commercial contractor with something to lose, an owner's rep, and an independent peer reviewer. The verification program was sized correctly — expensive enough to be credible, not so bloated it ate the savings. The team told the client the truth quickly when things went wrong in August 2021, which is the only reason the relationship survived that month intact.

What went wrong: our investigation density in the northeast quadrant was scoped against a site-average obstruction risk instead of the specific, known risk of a former rail alignment our own historical research had flagged. That's a process failure, not a bad-luck failure, and it cost $1.9 million and three weeks we didn't need to lose. I own that.

What I'd do differently: weight investigation density by historical land-use risk within a site, not just by area or uniform grid spacing. A former rail alignment identified in Sanborn maps deserves denser probing ahead of ground improvement production than an area with no such history. I now build that weighting explicitly into investigation scopes, and ask Raj and Emily to flag it before I sign off on any investigation program on a site with an industrial or fill history.

## Transferable Lessons

1. **Zone large-footprint structures by load and tolerance before defaulting to a uniform foundation type.** Transfers to any venue, warehouse, or campus-scale structure with mixed load intensity. Does *not* transfer to structures with genuinely uniform loading (a single-story tilt-up warehouse on a clean site) — there's no zoning opportunity if there's no load variation.

2. **Rigid inclusions are a serviceability tool, not a capacity tool.** They work when tolerance is generous and load is distributed. They do not substitute for deep foundations under concentrated, tolerance-sensitive elements. Does not transfer to sites where the compressible layer is thick and soft enough that even a stiffened platform can't control settlement to the required tolerance — verify with data.

3. **Every aggressive design decision needs a verification budget, sized before you claim the savings.** The $1.6 million wasn't overhead — it was why the peer reviewer and the EOR signed off. Transfers broadly, but doesn't mean every project needs a full instrumented test section; scope should scale to how far the design deviates from precedent.

4. **Investigation density should be weighted by land-use history, not spread uniformly.** August 2021 taught us this the hard way. Transfers to any site with fill, industrial history, or multiple generations of grading. Does not transfer to greenfield sites with clean, well-documented history — uniform density is fine there.

5. **Settlement-compatibility at the interface between two foundation systems is its own design problem, not an afterthought.** Ben Halloran was right to push on this. Anyone proposing a hybrid system needs to treat the interface as a first-class design element with its own criteria.

6. **Tell the client the bad news yourself, immediately, with a number.** The August 2021 event didn't damage the relationship because Gail Thornton heard about it from me first, and heard a dollar figure, not a vague "we're investigating." Applies to every project without exception.

## Closing Reflection

I was in the stands on opening day in April 2024, and I didn't tell most people around me what I actually do for a living — it's a hard thing to explain over garlic fries. But I stood on that concourse level knowing exactly what was under my feet: the rigid inclusions, the transition details at every interface, the buttress line holding the channel-side edge quiet instead of spreading two and a half feet toward the water in the next big earthquake. Nobody in that crowd will ever know the foundation package came in $47 million under the number everyone had accepted as normal, and that's fine. The point was that the ground did exactly what we told the owner it would do, at a price they could afford, on a schedule that let them open when promised. That's the whole job, stripped of the tables and change orders and the one bad month in August. Get it right, prove it, and don't let the client find out the hard way.

---

*Corpus note: This retrospective is a 100% synthetic artifact created for the NJIT Fall 2026 Knowledge Factory capstone, sponsored by Langan. All names, firms, projects, and figures are fictional and invented for training and evaluation purposes only.*
