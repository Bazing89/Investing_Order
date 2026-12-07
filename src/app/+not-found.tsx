import { router } from "expo-router";
import { Shell } from "@/components/investing/shell";
import { Card, Txt, Button } from "@/components/investing/ui";
export default function NotFound() {
  return (
    <Shell title="Page not found">
      <Card>
        <Txt>
          This page could not be found. Your plans are still in your workspace.
        </Txt>
        <Button onPress={() => router.replace("/")}>Back to Overview</Button>
        <Button secondary onPress={() => router.push("/plans")}>
          Open My plans
        </Button>
      </Card>
    </Shell>
  );
}
