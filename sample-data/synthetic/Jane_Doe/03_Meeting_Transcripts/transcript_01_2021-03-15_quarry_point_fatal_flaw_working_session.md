# Meeting Transcript 01 — Quarry Point Internal Fatal-Flaw Working Session

**Project:** Quarry Point Mixed-Use Redevelopment — Wexbridge, CT (Langan No. 190114001)
**Date:** Monday, March 15, 2021
**Time:** 8:00 AM – 9:12 AM
**Location:** Langan CT Office, Conference Room B / Teams hybrid
**Meeting type:** Internal technical working session (called by J. Doe)

**Attendees:**
- Jane Doe, PE — Senior Principal (chair)
- Marcus Bell, PE — Project Manager
- Sofia Reyes, PE — Water Resources Lead
- Rick Sandoval, PE — Geotechnical Principal
- Nate Kim, EIT — Staff Engineer
- Ben Whitaker — Senior Design Technician (CAD)
- Priya Raman, EIT — Staff Engineer (observing)

---

**[08:00:14] Jane Doe:** Thanks for coming in early. Ben, before anything else — did production stop?

**[08:00:22] Ben Whitaker:** Stopped. I pulled the C-300 and C-500 series off the board Sunday night when your email came in. Two people were going to be plotting the 60% set at nine this morning, so that was close.

**[08:00:36] Jane Doe:** Good. That's the most expensive thing we did today and it took you four minutes. Everyone note that.

Okay. I want to run this the way I run all of these. We're not here to decide what to do yet. We're here to get the facts on the table without anyone defending anything. Nobody is in trouble. I've made this exact mistake, and I'll tell that story later if we have time. Sofia, start me at the beginning. What did the model assume?

**[08:01:10] Sofia Reyes:** The northwest basin was modeled as an infiltration facility. Bottom elevation 214.5, an infiltration rate of 2.4 inches per hour, static storage of about 41,000 cubic feet, and full drawdown within 36 hours after the water quality event.

**[08:01:31] Jane Doe:** Where did 2.4 come from?

**[08:01:36] Sofia Reyes:** The 2019 preliminary geotech memo. Table 3. It gave a design infiltration rate for the northwest quadrant based on the soil classification.

**[08:01:48] Jane Doe:** Rick, is that your table?

**[08:01:52] Rick Sandoval:** It's my table, and it's correctly labeled. It says "preliminary, based on USDA soil survey mapping, subject to confirmation by field testing." That was written in April 2019 before we had a single boring on the site.

**[08:02:10] Jane Doe:** And then we drilled.

**[08:02:13] Rick Sandoval:** We drilled in September 2019. Six borings. In the northwest quadrant we hit refusal between 216 and 218 in three of them, and one at 215.2. Seasonal high groundwater in MW-3 came back at 215.8 in the March 2020 round and 215.6 this month.

**[08:02:37] Jane Doe:** So the design bottom is a foot to three and a half feet below rock, and a foot below groundwater.

**[08:02:44] Rick Sandoval:** Correct.

**[08:02:46] Jane Doe:** Sofia, I want to be precise here because precision is how we avoid blame turning into a fight. Did you see the September 2019 boring logs?

**[08:02:57] Sofia Reyes:** They're in the project folder. I didn't go back to the model after they came in. The drainage concept was set in July, it was approved by the client in August, and after that my next scheduled task wasn't until the 30% set in January 2020. Nobody flagged that the borings changed an input.

**[08:03:20] Jane Doe:** Marcus?

**[08:03:23] Marcus Bell:** That's on me. The borings came to me. I read them for foundation implications because that's what I was thinking about that week — Curtis was asking about the podium garage. I filed them. I never asked what else in the design depended on subsurface conditions.

**[08:03:42] Jane Doe:** All right. I want everyone to sit with that sentence for a second, because it's the actual finding of this meeting, and it's bigger than one basin.

New information arrived. It was accurate. It was filed correctly. It was read by a competent engineer. And nobody asked the question "what earlier decision does this invalidate?" That question has no owner on this project. It has no owner on most projects. That's a management design flaw, not a personal failure, and it's the thing we're going to fix.

Nate, you've been quiet. Why does this happen?

**[08:04:22] Nate Kim:** Because... the borings answered the question somebody asked. They answered "can we found the garage." Nobody asked them the other question.

**[08:04:33] Jane Doe:** Right. Data gets read against the question that triggered it and nothing else. That's human. So we build a process that doesn't depend on people being superhuman. Marcus, from today: every project you run gets an assumption log. One page. Every assumption that a downstream design depends on, who owns it, what would falsify it, and the date it was last confirmed. When new data comes in, somebody walks the log. Fifteen minutes a month.

**[08:05:01] Marcus Bell:** Understood. I'll build it today and back-fill it for this project.

**[08:05:07] Jane Doe:** Good. Now the engineering. Sofia, you ran it with infiltration at zero. What's the number?

**[08:05:16] Sofia Reyes:** If the basin becomes pure detention with no infiltration, we're short about 27,000 cubic feet of storage to meet the peak rate requirements for the 10-, 25-, and 100-year events. And separately we lose the entire water quality treatment credit, because we were taking it as infiltration.

**[08:05:38] Jane Doe:** Two problems, then. Quantity and quality. They have different solutions and I want to keep them separate in our heads, because when people conflate them they design something that half-solves both. Take quantity first. Twenty-seven thousand cubic feet. What's that in land?

**[08:05:57] Sofia Reyes:** At four feet effective depth, roughly 7,000 square feet of additional surface basin. Call it a sixth of an acre.

**[08:06:08] Jane Doe:** Which we do not have, because the site is at 22% open space against a 20% requirement and every square foot is committed. Ben, is that right?

**[08:06:19] Ben Whitaker:** Twenty-two point four. We have about 3,000 square feet of slack, and half of that is in strips too narrow to hold water.

**[08:06:29] Jane Doe:** So surface storage is off the table. Options?

**[08:06:34] Sofia Reyes:** Subsurface chambers or oversized pipe under the parking field. Or an underground vault. Or we reduce the required storage by discharging to the Hillyard Street system at a higher permitted rate, if the system can take it.

**[08:06:51] Jane Doe:** Hold on that last one — that's the one that changes the project's politics, so let's do the engineering ones first. Rick, chambers under the parking field. What's under there?

**[08:07:03] Rick Sandoval:** Better ground than the northwest. Boring B-4 in the middle of that field shows sand and gravel fill to about eleven feet, no refusal, groundwater at 208. It's actually the best infiltration prospect on the site and nobody looked at it because the concept put the basin in the corner where the land was left over.

**[08:07:26] Jane Doe:** Say that again for the record, Rick, because that's a lesson worth more than this project.

**[08:07:32] Rick Sandoval:** The stormwater facility was located where the land was left over after everything else was placed, not where the ground was capable.

**[08:07:41] Jane Doe:** Every one of you will do this at some point. The site layout gets set by the architect and the pro forma, and stormwater inherits the scraps. Then we spend six months engineering around ground that was never going to work. On your next project, put the subsurface data on the table during the first layout meeting. Fight for it there. You will lose the argument sometimes, but you'll lose it in month one instead of month eighteen.

Okay. Sofia, is a chamber field under the parking viable?

**[08:08:12] Sofia Reyes:** Preliminarily, yes. If we get an infiltration rate anywhere north of about 0.8 inches per hour we can size a chamber field of roughly 9,000 square feet that handles both the quantity shortfall and the water quality volume. It sits under the parking field, which is a cover and loading question for Rick, and it's a maintenance access question for the client.

**[08:08:39] Jane Doe:** What do you need to know that you don't know?

**[08:08:43] Sofia Reyes:** Actual field infiltration testing in that area. Not soil classification — an actual test at the proposed bottom elevation.

**[08:08:52] Jane Doe:** Rick, how fast and how much?

**[08:08:56] Rick Sandoval:** Three test pits with double-ring infiltrometer testing at design depth. I can have a rig there Thursday if the client signs today. Ten working days to a memo. Under $25,000.

**[08:09:12] Jane Doe:** Twenty-five thousand dollars against a redesign that would otherwise cost us three weeks of everyone's time and a filed application that gets denied. That's the trade every time. An expensive question now is a cheap answer later.

Nate — pushback. Tell me why this plan is wrong.

**[08:09:31] Nate Kim:** Um. Chambers under parking means the maintenance burden goes to the owner forever, and the owner is going to be a condominium association eventually. If it clogs in year twelve, nobody's jetting it.

**[08:09:47] Jane Doe:** That is exactly the right objection and it's the one that never gets raised in these rooms. Say more.

**[08:09:54] Nate Kim:** So either we design in redundancy — pretreatment that's actually accessible, isolator rows, something you can inspect without closing the whole lot — or we're designing a system that works on paper and fails in service.

**[08:10:10] Jane Doe:** Sofia, take that as a directive, not a suggestion. Whatever we design, I want the maintenance sequence drawn on a sheet: here's the manhole you open, here's the truck's parking spot, here's the three hours it takes. If I can't draw the maintenance, I don't believe the design.

**[08:10:29] Sofia Reyes:** Understood.

**[08:10:31] Jane Doe:** Now the Hillyard Street option, because we can't ignore it. Marcus, what do you know about that system's capacity?

**[08:10:40] Marcus Bell:** Almost nothing quantitative. It's a 30-inch line built in the sixties. Ray Dubinski has said informally that the Hillyard corridor "surcharges in big storms." There's no model.

**[08:10:54] Jane Doe:** Then we do not build a solution that depends on it. Let me be blunt about why. Hillyard Street is where the organized neighborhood opposition lives. They have been at every meeting since 2019 and their entire complaint is water. If our answer to a stormwater problem is "we'll discharge more into the pipe under your street," we hand them the argument, we hand the commission a reason to continue, and we lose a cycle. It might even be defensible engineering. It's suicidal politics, and politics is part of the design constraint whether we like it or not.

**[08:11:29] Marcus Bell:** Agreed.

**[08:11:31] Jane Doe:** So the plan is: chamber field under the parking, contingent on infiltration testing, with an on-site detention fallback if the rate comes back low. Sofia, I want the fallback sketched at the same time as the primary, not after. If the test disappoints, I don't want a two-week gap while we start thinking.

**[08:11:52] Sofia Reyes:** I'll run both.

**[08:11:55] Jane Doe:** Now the client call. Marcus, we're calling Curtis Lang at eleven. Here's how it goes and I want you to watch the structure, because you'll do this without me eventually.

One: what we found, in one sentence, without hedging. "The infiltration basin can't work; the borings show rock and groundwater above the design bottom."

Two: how we found it. In-house, during our own review, before the set was issued and before we filed. That matters and we should say it plainly, not smugly.

Three: what it costs. Three weeks and roughly $40K of redesign, plus $25K of testing. And then immediately the comparison: if this had been filed and denied, it's a full cycle — six to eight months of carry on a $34 million project.

Four: what we need from him. A yes on the testing today, because the rig availability is real.

Five: what we're doing so it doesn't happen again. The assumption log.

**[08:13:04] Marcus Bell:** Do I lead or do you?

**[08:13:07] Jane Doe:** I lead. This is a principal-level piece of bad news and it should come from a principal — that's not about your competence, it's about signaling to the client how seriously we take it. You do the second half, the plan. Clients need to hear the person who's going to fix it, not just the person who's apologizing.

**[08:13:27] Marcus Bell:** Understood.

**[08:13:30] Jane Doe:** And Marcus — do not let him get you into a fee argument on this call. He'll try. He's a good operator and his instinct will be to test whether we'll eat the redesign. The answer today is "let's solve the engineering first and we'll deal with commercial terms separately this week." Don't concede and don't fight. Defer.

**[08:13:52] Priya Raman:** Can I ask something?

**[08:13:54] Jane Doe:** Please.

**[08:13:56] Priya Raman:** Should we eat the redesign?

**[08:14:00] Jane Doe:** Honest answer: partly, and I'll decide with Greg this week. Here's how I think about it. The preliminary rate was clearly labeled as preliminary — technically we're clean. But a client doesn't hire us for technically clean. Somebody on our side should have connected the borings to the drainage model, and if I were Curtis I'd expect that. So my instinct is we absorb the redesign hours and he pays for the testing, which he'd have paid for anyway. That costs us maybe $40K and buys a client who tells other developers that Langan found its own problem and fixed it on its own dime. That's a bargain.

But I want you to notice the reasoning. It isn't generosity and it isn't guilt. It's a judgment about what the relationship is worth over ten years versus what the invoice is worth this month. Make that calculation consciously. People who make it unconsciously either give away everything or nothing.

**[08:15:02] Jane Doe:** Follow-ups. I'll read them back.

Rick — mobilize three test pits with infiltration testing at the parking field, contingent on client authorization today. Memo in ten working days.

Sofia — parallel sizing for the chamber field and the detention-only fallback, plus the maintenance access sheet. Preliminary numbers to me by Wednesday close.

Marcus — assumption log built today, back-filled for this project by Friday, and circulated as a template to the group. Also, you're on the client call at eleven.

Ben — production stays stopped on C-300 and C-500. Everything else can proceed. I'll tell you when to restart; do not restart on a verbal from anyone else.

Nate — you raised the maintenance point. Own it. I want a half-page from you by Friday on how this system gets maintained in year fifteen by a condo association with a $6,000 budget line. Be pessimistic.

Priya — sit in on the eleven o'clock call and say nothing. Then write me three paragraphs on what you noticed about how Curtis reacted. Not what he said. How he reacted.

**[08:16:14] Marcus Bell:** Anything to the client in writing before eleven?

**[08:16:19] Jane Doe:** No. Never put a discovery like this in writing before the phone call. He should hear it in a voice where he can ask questions, not read it and stew for two hours. Written confirmation follows within the hour after — same content, no softening, no new information. Call first, then paper. That ordering has saved me more relationships than anything else I do.

**[08:16:44] Jane Doe:** Last thing, and then we're done. Somebody in this room is going to feel bad today. Probably more than one of you. I want to close that off.

I once designed a detention system on a site in Millbrook that I was certain drained to the north. It drained to the north for four hundred feet and then, under a stone wall that predated the Civil War and did not appear on any plan, it went east into somebody's pasture. I found that out from a farmer, in April, standing in his field. That project cost my firm about $300,000 and cost me a year of sleeping badly.

The difference between that and today is that today we found it ourselves, at 60%, with nothing built. That's not luck. That's the review process working exactly as designed. This is a good day. It just doesn't feel like one until about Thursday.

Eleven o'clock. Marcus, my office at 10:45.

**[08:17:41] — Meeting adjourned —**

---

**Action items:**

| # | Owner | Action | Due |
|---|---|---|---|
| 1 | R. Sandoval | Three test pits + infiltration testing at parking field | Memo by 3/29/2021 |
| 2 | S. Reyes | Parallel sizing: chamber field + detention-only fallback; maintenance access sheet | 3/17/2021 |
| 3 | M. Bell | Build assumption log; back-fill Quarry Point; circulate template | 3/19/2021 |
| 4 | B. Whitaker | Hold C-300/C-500 production until released by J. Doe | Ongoing |
| 5 | N. Kim | Half-page memo: long-term maintenance viability of subsurface system | 3/19/2021 |
| 6 | P. Raman | Observation memo on client call dynamics | 3/17/2021 |
| 7 | J. Doe / M. Bell | Client call with C. Lang, 11:00 AM; written confirmation within 1 hour | 3/15/2021 |
