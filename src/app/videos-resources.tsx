import { SiteHub } from "@/components/investing/site-hub";

export default function VideosResources() {
  return (
    <SiteHub
      title="Videos & Resources"
      subtitle="Watch the series and find practical reference material."
      intro="A growing library for long-form video series, downloadable guides, checklists, and prompts."
      items={[
        { title: "How Capital Actually Compounds", description: "Planned video playlist on compounding, time, and the structures that shape long-term outcomes.", tag: "VIDEO SERIES" },
        { title: "Real Policy Case Studies", description: "Planned walkthroughs of insurance illustrations, policy costs, and case-specific questions.", tag: "VIDEO SERIES" },
        { title: "Structure Beats Products", description: "Planned series on evaluating financial structures before choosing a product.", tag: "VIDEO SERIES" },
        { title: "How Products Are Really Sold", description: "Planned coverage of incentives, sales narratives, and product distribution.", tag: "VIDEO SERIES" },
        { title: "Frameworks", description: "A home for reusable decision frameworks and educational explainers.", tag: "VIDEO SERIES" },
        { title: "Guides, checklists & prompts", description: "Planned downloads include a NIIT briefing, 2026 tax-bracket playbook, illustration audit guide, and AI audit prompt.", tag: "DOWNLOADS" },
      ]}
    />
  );
}
