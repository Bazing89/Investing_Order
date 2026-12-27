import { Head } from "expo-router/head";
import { Shell } from "@/components/investing/shell";
import { HomeContent } from "@/components/home/home-content";

export default function Home() {
  return (
    <>
      <Head>
        <title>Rao’s Rendezvous — Wealth, Cross-Border &amp; Self-Inquiry</title>
        <meta
          name="description"
          content="Plain-English tools and essays on tax-smart investing, US–India life, and the deeper questions behind our choices."
        />
      </Head>
      <Shell hideHeading hideFooter title="Rao’s Rendezvous">
        <HomeContent />
      </Shell>
    </>
  );
}
