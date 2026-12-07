import type { Persona, DailyUsage, DemoDocument } from "../types";

// FICTIONAL DEMO DATA: no live persona or usage API exists yet. Replace with API calls when available.
export const DEMO_AS_OF = "2026-10-08";

export const DEMO_PERSONAS: Persona[] = [
  {
    id: "a-structural",
    name: "Structural Engineering Guide",
    knowledgeSource: "Example structural engineering knowledge collection",
    scope: "sector",
    discipline: "Structural Engineering",
    role: "Sector-wide knowledge guide",
    expertise: ["Steel framing", "Seismic retrofit", "Load calculations"],
    description: "Covers common framing decisions, design reviews, and building retrofit practices across the structural engineering sector.",
  },
  {
    id: "a-geotech",
    name: "Geotechnical Engineering Guide",
    knowledgeSource: "Example geotechnical engineering knowledge collection",
    scope: "sector",
    discipline: "Geotechnical Engineering",
    role: "Sector-wide knowledge guide",
    expertise: ["Soil borings", "Deep foundations", "Slope stability"],
    description: "Covers ground investigation, foundation selection, and slope stability practices across the geotechnical engineering sector.",
  },
  {
    id: "a-civil",
    name: "Civil Engineering Guide",
    knowledgeSource: "Example civil engineering knowledge collection",
    scope: "sector",
    discipline: "Civil Engineering",
    role: "Sector-wide knowledge guide",
    expertise: ["Stormwater", "Grading", "Municipal permitting"],
    description: "Covers site planning, drainage design, and permitting practices across the civil engineering sector.",
  },
  {
    id: "a-environmental",
    name: "Environmental Practice Guide",
    knowledgeSource: "Example environmental practice knowledge collection",
    scope: "sector",
    discipline: "Environmental",
    role: "Sector-wide knowledge guide",
    expertise: ["Phase I/II assessments", "Brownfields", "Groundwater"],
    description: "Covers site assessment, brownfield redevelopment, and remediation planning across the environmental sector.",
  },
  {
    id: "a-survey",
    name: "Example Surveyor",
    knowledgeSource: "Fictional individual: Surveyor A",
    scope: "individual",
    discipline: "Land Surveying",
    role: "Individual survey professional example",
    expertise: ["Boundary resolution", "Topographic mapping", "Easements"],
    description: "Covers boundary review, topographic mapping, and survey control through practical field experience.",
  },
  {
    id: "a-mep",
    name: "Example Building Systems Engineer",
    knowledgeSource: "Fictional individual: Engineer B",
    scope: "individual",
    discipline: "MEP Engineering",
    role: "Individual building systems professional example",
    expertise: ["HVAC design", "Energy modeling", "Commissioning"],
    description: "Covers HVAC design, energy modeling, and commissioning through practical building systems experience.",
  },
];

const dayMs = 86_400_000;
const toDate = (ms: number) => new Date(ms).toISOString().slice(0, 10);

// Deterministic pseudo-usage for the 90 days ending at DEMO_AS_OF, so totals are reproducible.
const weights = [5, 4, 3, 2, 2, 3];
const end = Date.parse(DEMO_AS_OF);

export const DEMO_USAGE: DailyUsage[] = [];
for (let d = 89; d >= 0; d--) {
  const ms = end - d * dayMs;
  const weekday = new Date(ms).getUTCDay();
  if (weekday === 0 || weekday === 6) continue;
  DEMO_PERSONAS.forEach((persona, i) => {
    // Personas 4 and 5 are quiet for a stretch so "active personas" varies by range.
    if ((i === 4 && d < 60 && d > 12) || (i === 3 && d < 25 && d > 9)) return;
    const n = Math.floor(((d * 7 + i * 5) % 6) * (weights[i] / 5) + (d < 45 ? 1 : 0)) ;
    if (n > 0) DEMO_USAGE.push({ date: toDate(ms), personaId: persona.id, conversations: n });
  });
}

export const DEMO_DOCUMENTS: DemoDocument[] = DEMO_PERSONAS.flatMap((persona, i) =>
  Array.from({ length: 6 + i * 2 }, (_, k) => ({
    id: `${persona.id}-doc-${k + 1}`,
    personaId: persona.id,
    addedOn: toDate(end - ((k * 13 + i * 7) % 85) * dayMs),
  })),
);
