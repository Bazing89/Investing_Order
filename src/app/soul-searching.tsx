import { SiteHub } from "@/components/investing/site-hub";
import { SubscribeBanner } from "@/components/home/subscribe-banner";

export default function SoulSearching() {
  return (
    <SiteHub
      title="Soul Searching"
      subtitle="Going Inwards: inquiry into self, existence, and purpose."
      intro="Essays in Advaita Vedānta and self-inquiry, alongside reflections on building wealth without losing sight of what matters."
      items={[
        { title: "Self-inquiry and Advaita Vedānta", description: "Essays exploring awareness, identity, and the questions beneath everyday life.", tag: "GOING INWARDS" },
        { title: "Wealth and purpose", description: "Reflections on pursuing financial security while staying attentive to meaning and inner life.", tag: "LIFE & MONEY" },
        { title: "Rao’s Reflections", description: "Cross-cutting writing on systems thinking, AI, society, and conditions that support self-inquiry.", tag: "REFLECTIONS" },
      ]}
    >
      <SubscribeBanner publication="inwards" />
    </SiteHub>
  );
}
