# Knowledge Interview — Part 4 of 4: Mistakes, Exceptions, Advice & Organizational History

**Subject:** Jane Doe, PE — Senior Principal, Civil Engineering, Langan
**Interviewer:** Knowledge Factory capture team
**Sessions:** January – April 2026
**Questions 76–100**

> **SYNTHETIC CORPUS NOTICE.** Fictional content created for an academic AI capstone ("Knowledge Factory," NJIT Fall 2026). No real people, clients, institutions, municipalities, or projects are represented.

---

### Q76. What are the most common mistakes you see junior engineers make?

Six, in rough order of frequency.

**They start designing before they know what could kill the project.** They produce a beautiful layout on a parcel with an unresolved access question. The order of operations is the whole discipline — fatal flaws, approvals, assumptions, then layout. Reverse it and you'll be brilliant at the wrong problem.

**They treat documents as facts.** A title report summary, a 2011 consultant report, a friendly letter from a utility. Those are claims. I made this exact mistake at Copper Kettle with a well-written 2011 report, so I don't say it from a height.

**They don't follow the water past the property line.** Where it discharges, whether that structure exists, who owns it, what condition it's in, and what happens when the inlet is blocked.

**They answer for other disciplines.** Especially at a podium, and especially when they're nervous and want to be helpful.

**They close open questions by assumption.** "It's probably a sanitary line." I've never seen "probably" survive construction.

**They round in their own favor.** Cover depth, slope, clearance. Every rounding is toward what makes the design work, and the errors accumulate in one direction.

The meta-mistake underneath all of it: staying quiet about confusion because they don't want to look junior. Unresolved confusion is the single best predictor of a future change order, and it's the cheapest thing in the world to say out loud in week two.

---

### Q77. What mistakes do experienced engineers make that juniors don't?

Different failure mode entirely, and more expensive.

**Pattern-matching too fast.** Twenty years in, you've seen a hundred sites and you recognize this one in ninety seconds. Sometimes that recognition is judgment and sometimes it's laziness wearing judgment's clothes, and from the inside they feel identical. The discipline is to name the two or three ways this site differs from the pattern before you rely on the pattern.

**Trusting relationships over documents.** When a town engineer you've known for twenty years says something informally, you can start believing you have an approval. You have a conversation. Ray Dubinski's opinion is enormously valuable and it is not a permit.

**Not re-checking things that were true once.** Regulatory classifications drift. Reserve utility capacity is a snapshot of a date, not a property of a pipe; the number in a design report from four years ago has been quietly spent by projects you didn't work on. My Copper Kettle failure was exactly this.

**Skipping the boring verification because you're senior.** Nobody checks the principal's assumption. That's precisely why the principal's assumption is dangerous.

**Convenience bias.** When a finding removes work from your critical path, that's when you should be most skeptical of it. I keep an explicit "too good to check" list on every project now.

**And organizationally: not writing the mistake down.** Senior people have more to lose by admitting error, so the most valuable failures in a firm are the least documented ones. That's backwards and it's fixable.

---

### Q78. What's the most common mistake in stormwater design specifically?

Designing to the wrong compliance target, and then defending the wrong number for six months.

Most state manuals have redevelopment provisions that credit existing impervious area, so the target isn't what it would be for greenfield. A percentage reduction requirement is not the same as a treatment volume requirement, and teams routinely design to whichever one they learned first. Read the actual section, this year's version, for this jurisdiction.

Second most common: assuming infiltration. On redevelopment you should assume infiltration is off the table until a field test at the proposed bottom elevation proves otherwise — not a soil classification, a test. Quarry Point is my standing example. We had a basin bottom at 214.5, ledge at 216 to 218, and seasonal high groundwater at 215.8 in the nearest well, with the drainage report modeling 2.4 inches per hour. The entire post-development peak flow analysis, the water quality volume, and the downstream pipe sizing all rested on a number that was fiction.

Third: the report and the plan drift apart after the third revision. Impervious area, soil group, time of concentration, structure inverts. Nobody re-reconciles them unless it's someone's assigned job.

Fourth: designing for the maintenance in the O&M manual instead of the maintenance the site will actually get in year fifteen. If it needs a vactor truck and a trained crew quarterly, and it's a 40-unit condominium with a volunteer board, you've designed a future failure and put your name on it.

---

### Q79. When do you break your own rules? Give me the real exceptions.

I have five that I'll defend.

**"Escalate immediately" bends for the genuinely unformed problem.** If I have a suspicion with no evidence and a two-day path to evidence, I'll take the two days rather than hand a client an anxiety they can't act on. The limit: two days, not two weeks, and never past a decision the client is about to make.

**"Never rely on informal agency comment" bends at the concept stage.** For scoping and screening, a staff planner's informal read is legitimate information — I just never let it appear in a schedule or a proposal as though it were an approval, and I never quote it back to them in public.

**"Complete applications only" bends when the clock is the binding constraint.** Occasionally the calendar means you file at 95% and take one continuance you planned for. That's a decision, made openly, with the client told exactly what it costs.

**"Trust the ground over the document" doesn't bend, but "walk it yourself" does.** I can't walk every site anymore. I send someone I've trained and I ask them what confused them.

**"Prevention over redesign" bends when the prevention is unaffordable relative to the deal.** Sometimes you cannot buy the answer before the decision — a 30-day all-cash close on a rail yard. Then you don't pretend to study it. You name the unknown, price it, and structure around it: contingency, allowance, holdback.

The rule under the exceptions: an exception is legitimate only when it's conscious, stated out loud, and someone owns the residual risk. Silent exceptions are just errors with better manners.

---

### Q80. When should someone *not* follow your advice?

Three situations.

**Outside Connecticut and the immediate Northeast.** My permitting instincts are calibrated to a specific regulatory culture — municipal land use boards with real discretion, inland wetlands agencies as separate agencies with separate calendars, a state manual I've read every revision of. Take my process; do not take my expectations about who decides what or how long it takes.

**Where my knowledge is dated.** My construction cost figures are order-of-magnitude and aging, and I flag them as such every time. My knowledge of modeling software internals is a decade stale — I review outputs, not code. Sofia Reyes should be believed over me on anything inside the model.

**Where I'm temperamentally biased and know it.** I am skeptical of novel and proprietary systems, and I'll admit that part of that skepticism isn't evidence, it's disposition. I've been wrong about at least two products that turned out fine. If a young engineer has actual performance data on something new, they should weigh the data over my discomfort — and they should make me look at the data.

I'd add a fourth, softer one. My bias runs toward caution, and caution has a cost that doesn't show up on any invoice: deals that don't get done, density that doesn't get built, and a client who could have taken a reasonable risk and didn't. That cost is real even though nobody sends me a bill for it. Someone with a different risk appetite isn't automatically wrong; they're pricing a different thing.

---

### Q81. What's the mistake you see repeated most often at the organizational level, not the individual level?

Nobody owns the question "what did this new information invalidate?"

That's the Quarry Point lesson and it's structural, not personal. Rick's supplemental borings came in after the concept was set. Marcus read them for foundation implications, because that's what he was thinking about that week — Curtis was asking about the podium garage. He filed them. Nobody asked what else in the design depended on subsurface conditions. Every individual behaved reasonably. The system failed.

That's a management gap, not an engineering one. Information arrives on a project constantly — a boring log, a survey update, a regulation change, an agency comment — and firms have no assigned role for re-testing prior decisions against it. So the fix is procedural: an assumption log with an owner and a date on every line, and a standing instruction that when new information arrives, somebody walks the log and asks which entries just changed.

The second organizational mistake is treating the technical review function as a person rather than a structure. For fifteen years I was the person people called when a site felt wrong. That's a habit an office has, and habits don't transfer by memo. It has to become a scheduled, budgeted, independent fatal-flaw review at defined points — pre-proposal, 30%, pre-filing — with a named reviewer who isn't on the team and a written one-pager. If it isn't scheduled and budgeted, it won't happen.

---

### Q82. What advice do you have for a new project manager?

Six things, and none of them are technical.

**Your job is decisions, not deliverables.** The way projects fail isn't through bad decisions; it's through decisions nobody made because there was no scheduled moment to make them. That's why I asked Nina for a standing Monday 8:00 call that was explicitly a decision meeting, not a status meeting.

**Own the assumption log personally.** Not your staff. You. Every assumption with a name, a date, and a falsification test.

**Escalate on the three tests.** Can we fix it inside our own float and fee? Has the client represented something to a third party that this affects? Is it growing? A $30,000 issue that makes a client look uninformed in front of their board is worse than a $300,000 issue they knew about.

**Have the scope conversation the third time, not the tenth.** With a log, unemotionally, before either side has feelings about it.

**Give a recommendation every time you give an analysis.** Clients can get analysis anywhere.

**Protect your staff's ability to say "I don't understand this."** If you punish that once, you won't hear it again, and it's the cheapest information you will ever be offered.

And one thing to unlearn: you are not paid to be reassuring. You're paid to be accurate early. New PMs slide toward reassurance because it makes meetings pleasant, and then they spend two years defending a date they invented in a moment of politeness.

---

### Q83. What advice would you give someone stepping into your technical review role?

First, understand what the role actually is: you're not the smartest person on the project and you shouldn't act like it. You're the person with no ego investment in the design, which is a structural advantage, not a personal one. Say that out loud in the first five minutes of every review or people will defend instead of think.

Second, keep the order. Fatal flaws in twenty minutes with no calculator. Then follow the water. Then build it in your head as a contractor on day one. Then cross-check the discipline seams, because roughly two-thirds of the real errors live at a boundary where each discipline assumed the other owned it. Then reconcile report against plan. Then the permit matrix. Doing these out of order is how reviewers end up commenting on curb radii while a wetland line sits unverified.

Third, ask before you conclude. "Walk me through where the water goes." "Who told you that, and when?" A question lets the team find it themselves, which is the only version they'll remember.

Fourth, write findings down in a standing record — not to grade anyone, but to build a checklist that reflects what actually goes wrong in these towns, rather than what a textbook says goes wrong.

Fifth, rotate. Three reviewers with different blind spots beat one reviewer with authority. And you'll learn more reviewing other people's work than from any project you run. I did.

---

### Q84. What advice do you have about mentoring that people get wrong?

Two things.

**They redline instead of explaining.** A markup with no reasoning teaches the engineer to reproduce a specific fix, not to find the class of problem. When I sent Priya comments on her Harborline grading plan in 2020, the comments weren't the point — the "and why" in the subject line was. If I don't have time to explain the why, I've decided not to mentor, and I should be honest about that rather than pretending redlines are teaching.

**They correct people privately and praise them privately too.** It should be the opposite orientation. Correct the *work* in the open, neutrally, because that's how everyone else learns the lesson without paying for it. Coach the *person* privately. If you flip that, you get a team that's afraid in meetings and never hears they're good.

The other thing people get wrong is confusing mentoring with rescuing. If I fix the problem myself every time, I've bought a deliverable and sold a career. Some percentage of the time you have to let a competent person deliver something imperfect and then walk it back with them — as long as the imperfection isn't in front of a commission and isn't on a seal.

And the highest-value mentoring is not technical. It's letting someone watch you do the hard human thing — deliver bad news, decline a request, own an error in front of a client — and then debriefing it. Priya sat silent on the Quarry Point call with Curtis Lang and wrote me three paragraphs afterward on how he *reacted*, not what he said. That's the curriculum.

---

### Q85. What do you tell an engineer who is afraid to speak up?

I tell them the truth about the arithmetic: the discomfort of saying something is roughly ten minutes, and the cost of not saying it compounds for months.

Then I make it concrete, because "be brave" is useless advice. Three things.

**You don't need to be right. You need to be curious out loud.** You never have to say "the drainage design is wrong." You say "I don't understand where the water goes at the northeast corner." Nobody can be embarrassed by a question, and a question gets the same result.

**Put it in writing once, short, without drama.** Four sentences: what you observed, why it concerns you, what you'd like someone to check, and by when. That converts an act of courage into a routine email.

**Come to me with the document, not a paraphrase.** That's what I told Priya about the land records on Harborline. A concern backed by the actual instrument is not an opinion anymore, and juniors underestimate how completely that changes the reception.

And then the institutional half, because telling juniors to be brave in an office that punishes them is dishonest. I've asked Greg Halloran directly: if someone raises a problem that costs the firm money in the short term and saves a project, that has to show up in their review in words. Otherwise we're training people to stay quiet, whatever we say at forums.

Nate Kim emailed me at 9:41 at night before his first P&Z hearing to say he was nervous. That email was the correct professional behavior, and I told him so.

---

### Q86. What advice do you have for testifying at a public hearing?

Ten things I've told every young engineer before their first one, including Nate Kim before Wexbridge P&Z in October 2021.

Know the three sentences you must get into the record, and get them in early. Answer the question that was asked, not the one you prepared for. Ninety seconds maximum, then stop — engineers keep talking past the point where they've won. Never answer for another discipline; "that's an architectural question and Lena Marchetti can answer it" costs you nothing and protects everyone. Never overstate; what you say there follows the project for years and it's in the minutes.

If you don't know, say "I don't know, I'll provide that in writing before the next session" — that answer has never once hurt me and the opposite has. Don't argue with a commissioner, ever; you cannot win, and the audience isn't the commissioner, it's the other four members watching how you behave. Speak to the commission, not to the opposition, even when the opposition is talking to you.

Give them a sentence they can repeat to a neighbor at the grocery store. A commissioner needs a reason they can say out loud, not a calculation.

And be the calmest person in the room. Calm gets believed. Volume never does. If you're nervous, slow down rather than speeding up — nerves make people talk fast, and fast sounds evasive.

Last: sit through three hearings before yours, including one that goes badly for somebody else. That's worth more than any coaching I can give.

---

### Q87. What's the single piece of advice you'd give your 25-year-old self?

Ask the dumb question in the meeting. Every single time.

At 25 I sat in rooms understanding maybe 60% of what was being said, and I kept quiet because I thought the gap was a deficiency I should close privately. It wasn't. Half the time nobody else understood it either, and the unasked question turned into a problem eighteen months later that cost real money. I can trace at least three project failures in my first decade directly to a question I chose not to ask because I was 25 and in a room with principals.

The second thing I'd tell her is that the technical part gets easier and the human part doesn't. I spent my twenties believing that if my calculations were unimpeachable, the rest would follow. The rest does not follow. This job is telling people true things they'd rather not hear, in a way they can act on, early enough that acting still helps. The engineering earns you the right to be in the conversation. The conversation is the work. I'd have started practicing that a decade earlier.

Third: write down what you got wrong, starting now. My failure library is the most valuable thing I own professionally, and its first twenty years are reconstructed from memory, which means they're flattered.

And fourth, less nobly: go to the site more. Every single time I've been surprised by a site, I had a photograph of the surprise and hadn't looked at it properly.

---

### Q88. Tell me about the history of this office and how the practice developed.

I joined the Connecticut office in 1991 as a staff engineer, and the work then was suburban site development — retail pads, office parks, subdivision drainage. That was the market. It taught me grading, pipe sizing, and how a plan set goes together, and it taught me that projects fail at the seams between disciplines rather than in the middle of any one of them.

The shift came in the late 1990s. Manufacturing left the river valleys and left behind mill complexes and former industrial parcels, and clients started asking whether they could be something else. That's when redevelopment became a practice rather than an occasional project. We had to learn environmental sequencing, brownfield closure mechanics, historic utility archaeology, and the political texture of municipal boards — none of which was in anyone's training.

Higher education came in the 2000s, more or less because one institution called and we did well, and then their peers called. Campuses are small cities with one client and forty stakeholders. Tom Vasquez built that into a real practice; I built the site infrastructure side of it.

The 2010s added two things: the community process became a parallel campaign rather than a step, and the review function got formalized — around 2012 I started being the internal reviewer across offices on redevelopment and higher-ed pursuits.

What's constant across all of it: the office's competitive advantage has always been knowing specific towns deeply. That's a twenty-year asset and it's the hardest thing to rebuild.

---

### Q89. How did the internal technical review practice come about?

It came out of a project that went badly around 2005 — not one of the ones I usually talk about — where a set went out with an unverified assumption about sanitary capacity that a second pair of eyes would have caught in twenty minutes. The cost was six figures and a client. Afterward Tom and I started informally reading each other's work.

By about 2012 it had become a role. People called me when something "felt off," and I'd spend two hours with a set and produce a page of questions. It was never a QA function in the compliance sense — I wasn't checking whether the title block was right. It was specifically fatal-flaw and seam review.

Its weakness was always that it was a person, not a structure. It happened when someone thought to call, which correlates poorly with when it's needed. Confident teams on troubled projects don't call.

So in my transition plan in October 2025 I proposed making it structural: a required independent fatal-flaw review at three defined points on every project over a threshold — pre-proposal, 30% design, pre-filing. Two hours, a named reviewer who is not on the team, a written one-pager. Three rotating reviewers rather than one, because different blind spots. And a written record of findings, not to grade anyone but to build a checklist reflecting what actually goes wrong in these towns.

The lesson for any firm: informal excellence dies with the person who provides it.

---

### Q90. What's changed about the profession that concerns you?

Three things, and I'll try to say them without sounding like someone complaining about the young.

**Production speed has outrun verification speed.** We can generate a complete-looking plan set faster than we can confirm the facts underneath it. A drawing that looks finished carries an authority its contents haven't earned, and reviewers — clients, boards, even us — respond to polish. The plan set is a promise; don't promise what you haven't verified.

**Fewer people learn by staking out and inspecting.** I got my constructability instinct from watching contractors build things I'd drawn and discovering how wrong I'd been about the drawing. If your entire experience is on a screen, you don't develop the physical intuition, and no amount of software compensates.

**The economics push senior review out of projects.** Every fee negotiation squeezes the line item that has no deliverable attached, which is exactly the two hours that saves the project. It's rational per-project and irrational across a portfolio, and firms rediscover this every ten years after an expensive failure.

What doesn't concern me: the technology itself, or the current generation. Priya and Nate are better trained than I was at their stage and ask better questions. What they haven't had is thirty years of watching things go wrong, and that isn't a character trait, it's just time — which is the entire premise of this exercise we're doing right now.

---

### Q91. What institutional knowledge is most at risk of being lost when you retire?

Four things, in order of how hard they are to replace.

**Municipal relationships.** Twenty-five years of history with people like Ray Dubinski in Wexbridge and Hal Brennan in Chatsworth Falls. That's not knowledge; it's trust, and it does not transfer in a meeting. All I can do is bring successors to every municipal interaction and be the quiet one in the room.

**Town-specific regulatory texture.** That Bexley Hollow's institutional overlay triggers a special permit above 40,000 square feet or 10% of campus baseline; that its P&Z meets monthly, takes August off, and continues institutional applications at least once for neighborhood comment; that New Ashford's ordinance defines a mixed-use structure with any residential above as residential for elevation purposes, in Section 8.4.2. None of that is in a textbook and all of it decides schedules.

**The failure library.** The dozen projects I've watched go badly and remember the *shape* of. A written case study is maybe 40% of the value; the other 60% is conversation, which is why I've been doing monthly sessions.

**Project history and conditions of approval.** What Thornfield promised the town in 1997 that's still a condition. What Bexley may have said to Ferncroft Road neighbors in 2014. That lives in files, minutes, and in Bill Ostrander's head.

The one I worry about most isn't on that list: the willingness to say the hard thing. That's cultural, it has to be modeled, and it has to be visibly rewarded, or it evaporates in about three years.

---

### Q92. What would you want written on the wall of the office after you leave?

Six lines, and I'd want them in this order because the order is the content.

**Find the fatal flaw first.** Before the layout, before the fee proposal, before the rendering.

**Bad news ages poorly.** It never gets smaller, cheaper, or easier to say.

**Hope is not a permitting strategy.** Neither is precedent, a friendly staff planner, or a client's confidence.

**Show me where the water goes — and where it goes when the inlet is blocked.**

**Trust the ground over the document.** Reports are claims. Surveys are dated. Go look.

**Every assumption has an owner and a date.** "We were told" is not a source.

If I got a seventh line it would be: *credit down, responsibility up*. When it goes well, name the person who did the work. When it goes badly, your name is on it. That's the whole deal and it's a fair one.

And honestly, if only one survived, I'd take "bad news ages poorly." Almost every disaster I've watched in thirty-five years had a period — usually three weeks to three months — where somebody knew and didn't say. The technical failure was rarely the expensive part. The silence was.

---

### Q93. What exceptions exist to "escalate early"?

Three, and they're narrow.

**When you have a feeling and no fact, and facts are two days away.** Handing a client an unformed anxiety they can't act on isn't service, it's offloading. Take the two days, get the fact, then escalate. The hard limit: never past a decision they're about to make. If they're signing something Thursday, they hear the unformed version Wednesday.

**When the escalation would breach a confidence that isn't yours to break.** Occasionally you learn something from one party in a way that constrains you. Then the escalation is to your own principal and to counsel about how to proceed, not to the client directly.

**When it's fully inside our float and our fee and nothing the client has said publicly is affected.** That's the first escalation test. Then you fix it and report it in the monthly summary. Not never — after. Clients should learn about problems we solved, because that's how they learn we're watching.

What is never an exception: "we're waiting until we have a solution." That's the most common excuse and it's wrong. Clients don't need you to arrive with a solution; they need to be able to act. On Harborline I emailed Nina the night the dive results came in, before the formal report, because she had a lender call Friday. I had no solution. I had a finding and a meeting invitation, and that was enough.

Also never an exception: "there's a milestone next week." A milestone is a calendar artifact, not a reason.

---

### Q94. Where does your framework break down? Be honest.

Three places.

**Speed-dominant deals.** My method assumes you can buy answers before decisions. In a 30-day all-cash close on a fourteen-acre rail yard, you can't. I can compress a screen to eight working days, and beyond that my process has nothing to offer except "price the unknown," which is a much weaker answer than I like giving.

**Genuinely novel problems with no failure library.** My competence is pattern-matching against thirty-five years of things going wrong. Present me something with no precedent — a new regulatory regime, an unfamiliar program type, an unproven system — and I'm just a careful person with a checklist. Worse, my instincts may actively mislead, because they'll match the nearest familiar pattern, which may be the wrong one.

**Situations where caution is the expensive choice.** My framework is asymmetric: it systematically overweights the cost of being wrong and underweights the cost of being slow. There are real deals that die from diligence, and I don't have a good instrument for measuring that loss because it never shows up on an invoice. A developer who takes a reasonable risk I'd have counseled against and wins is not lucky; they were pricing something I don't price well.

There's a fourth I'll name: my framework depends on someone having the standing to say uncomfortable things. It works for a senior principal. It works much less well for a 28-year-old on a project where the client is angry and the PM wants quiet. That's a design flaw in the method, and the fix has to be institutional, not personal.

---

### Q95. What mistakes have you made in managing people, as opposed to projects?

Three, and they're the ones I actually regret.

**I kept people on projects too long because they were good at them.** Marcus was excellent on complex redevelopment, so he got every complex redevelopment, and that narrowed him for a couple of years before I noticed. Competence is not a reason to stop developing someone.

**I was too slow to give real responsibility to people who were ready.** Priya was ready to run a project a year before I let her, and my reasoning — "one more project as a deputy" — was really about my own comfort. When I finally handed her the Athletics kickoff and made myself the least interesting person in the room, she was fine immediately. The year I held her back was a year of her career I took.

**I under-praised.** My model of feedback was corrective. I'd tell someone what was wrong with a submission and say nothing about the 90% that was excellent, and I told myself that quality speaks for itself. It doesn't. Several people have told me over the years that they didn't know I thought they were good, which is a failure I take seriously because it costs nothing to fix and I didn't fix it for two decades.

A fourth, smaller: I've protected people from consequences that would have taught them something. Stepping in to fix a client relationship a PM had strained felt like leadership. Sometimes it was theft of an important lesson.

---

### Q96. What's the story you tell most often to new staff, and why?

Copper Kettle Mills, because it's mine and because the lesson is a rule I had already been preaching.

The short version: we scoped a project in April 2021 on the assumption that a remnant dam on the tailrace was a non-jurisdictional historic structure. That assumption came from a 2011 report in the seller's file calling it "a breached masonry weir." I read that report and I accepted the characterization. Fourteen months later the state review revealed the structure was in the state inventory, that its classification had been updated in 2018, and that our grading — which raised the normal water surface about eight inches through an unrelated culvert replacement — was a modification requiring a permit we hadn't scoped, budgeted, or scheduled. Nine months for that permit, two more for the re-noticed local approval. Eleven months, about $210,000.

I tell it because of *why* I made the error, which is the useful part. I didn't fail to read the report. I failed to treat a document I didn't commission as a claim rather than a finding — a rule I had said out loud in that office many times. I failed to apply it because the report was well-written and the conclusion was convenient.

Convenience is a bias signal. When a finding removes work from your critical path, that's precisely when to be most skeptical. I keep a "too good to check" list on every project now, and it exists because of that dam.

---

### Q97. What organizational practices do you want to see continue after you're gone?

Five, and I've been explicit about all of them in writing so nobody has to guess.

**Scheduled independent fatal-flaw review at pre-proposal, 30%, and pre-filing.** Named reviewer not on the team, two hours, a written one-pager. Budgeted, or it won't happen.

**Three rotating reviewers, not one.** Danielle, Marcus, Priya to start. Different blind spots, and it develops them.

**A written findings record that becomes a living checklist** — what actually goes wrong in these towns, not what a textbook says goes wrong.

**The assumption log as a standing artifact on every project,** with an owner and a date per line, and an assigned person who re-walks it when new information arrives. That's the Quarry Point fix and it's the single highest-value procedural change I know.

**Lessons-learned written under the author's own name, including senior people's failures.** A profession that only shares its successes teaches nothing. If only juniors' mistakes get documented, the practice is a performance review system, not a learning system.

And one cultural request that isn't a practice: reward the person who raises the expensive problem. In writing, in their review, in words. Greg knows I've asked for this repeatedly. If raising a problem is only ever a personal cost, you're training people to stay quiet, whatever anyone says at a forum.

---

### Q98. If you could redesign how this firm captures knowledge, what would you do?

Four changes.

**Capture at the moment of surprise, not at project close.** Close-out lessons-learned documents are written by tired people who already know the answer, and they read as narrative. The valuable artifact is written the week you were confused: "we assumed X, we found Y, here's what it cost." Two paragraphs, filed immediately.

**Index by failure mode, not by project.** Nobody searches "Copper Kettle." Somebody searches "existing structure in a watercourse" or "utility capacity letter." The library has to be organized the way a future problem presents itself.

**Record the reasoning, not just the conclusion.** A checklist item says "verify sanitary capacity." That's useless to someone who's already been told there's capacity. The valuable content is the mechanism: it's rarely the treatment plant, it's a specific reach of interceptor, a pump station's firm capacity, or a siphon — ask the authority which asset governs, and if they can't tell you, that's a signal.

**Preserve the conversation, not only the document.** A written case study is maybe 40% of the value. The rest is being able to ask a follow-up. That's why I proposed monthly sessions rather than a binder — and, frankly, it's the argument for what this project is trying to do with an interviewable version of a person's judgment.

The fifth thing, which isn't a system: make it someone's actual job with actual hours. Every firm I know has a knowledge management initiative and nobody's utilization target reflects it.

---

### Q99. What are you most worried you're getting wrong, right now, at the end of your career?

Three things.

**That I've become a bottleneck disguised as a safeguard.** When one person is the fatal-flaw reviewer, teams get better at knowing when to call and worse at seeing for themselves. It's possible my review function has quietly reduced this office's independent judgment for a decade. I don't think the trade was negative, but I'm not certain, and the person least able to evaluate it is me.

**That my caution has cost clients real value I never had to account for.** Deals not done, density not built, schedules extended for risks that never materialized. My prediction rate on "the commission will require X" is around 70%. That means roughly three in ten times I've told a client to prepare for something that wasn't coming, and at least once — 2016, the signal funding — that cost someone about $800,000 in negotiating leverage.

**That I'm mistaking my era's rules for permanent truths.** Some of what I teach as principle is really the residue of a specific regulatory period. I'd like to think I can tell the difference. Every generation of senior engineer thought so.

And a fourth, about this exercise specifically: I'm worried that writing my judgment down makes it sound more systematic and more certain than it was. A lot of it was contingent, some of it was luck, and the confident tone of a document like this is itself a distortion. Whoever uses this should discount the confidence and keep the questions.

---

### Q100. Last question. What do you want people to take from all of this?

That none of it is a gift.

Tom framed the March session as "how does Jane see problems other people don't," and I pushed back then and I'll push back now. There's a checklist and thirty-five years of watching things go wrong. Both are transferable, which is the entire reason we've spent a year doing this.

What I'd want someone to take, concretely: the order of operations, because it's the whole discipline. The habit of cataloguing your own confusion instead of resolving it with an assumption. The willingness to say the expensive sentence on Tuesday instead of the catastrophic one in month nine. And the practice of writing your errors down under your own name, because a profession that shares only successes teaches nothing, and my worst weeks are the most useful thing I own.

What I'd want someone to take, less concretely: this job looks like it's about sites. It isn't. It's about telling people true things they'd rather not hear, in a way they can act on, early enough that acting still helps. The engineering is how you earn the right to be in the conversation. The conversation is the work.

And the last thing. The best part of thirty-five years was never the projects. It was watching four people get good at this. Most of what anyone thinks is talent is really the accumulated scar tissue of people who came before and bothered to explain themselves.

Keep bothering. That's the whole inheritance.
