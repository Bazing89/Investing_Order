import { useLocalSearchParams } from "expo-router";
import { LearnContent } from "@/components/investing/learn-content";

export default function Learn() {
  const { topic } = useLocalSearchParams<{ topic?: string }>();
  return (
    <LearnContent key={topic ?? "intro"} initialTopic={topic ?? "intro"} />
  );
}
