import { useFonts } from "expo-font";
import { useState } from "react";
import { Inter_400Regular } from "@expo-google-fonts/inter/400Regular";
import { Inter_500Medium } from "@expo-google-fonts/inter/500Medium";
import { Inter_600SemiBold } from "@expo-google-fonts/inter/600SemiBold";
import { Inter_700Bold } from "@expo-google-fonts/inter/700Bold";
import { PlusJakartaSans_600SemiBold } from "@expo-google-fonts/plus-jakarta-sans/600SemiBold";
import { PlusJakartaSans_700Bold } from "@expo-google-fonts/plus-jakarta-sans/700Bold";
import { Stack } from "expo-router/stack";
import { StatusBar } from "expo-status-bar";
import { ActivityIndicator, View } from "react-native";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { PlanProvider } from "@/features/plan-store";
import { RoleProvider, useRole } from "@/features/role-provider";
import { C } from "@/components/investing/ui";

export default function Layout() {
  const [loaded, error] = useFonts({
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
    Inter_700Bold,
    PlusJakartaSans_600SemiBold,
    PlusJakartaSans_700Bold,
  });
  // A font-load failure must not prevent access to plans; the system fallback remains usable.
  if (!loaded && !error)
    return (
      <View
        style={{
          flex: 1,
          backgroundColor: C.bg,
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <ActivityIndicator
          accessibilityLabel="Loading Investing Order"
          color={C.green}
        />
      </View>
    );
  return (
    <SafeAreaProvider>
      <PlanProvider>
        <RoleProvider>
          <StatusBar style="dark" />
          <Navigation />
        </RoleProvider>
      </PlanProvider>
    </SafeAreaProvider>
  );
}

function Navigation() {
  const { isAdmin, loading } = useRole();
  const [ready, setReady] = useState(false);
  // Wait for restored credentials on cold links, then keep navigation mounted
  // while sign-in handlers and foreground role refreshes finish.
  if (!loading && !ready) setReady(true);
  if (loading && !ready)
    return (
      <ActivityIndicator
        accessibilityLabel="Checking account access"
        color={C.green}
      />
    );
  return (
    <Stack
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: C.bg },
        animation: "none",
      }}
    >
      <Stack.Protected guard={isAdmin}>
        <Stack.Screen name="admin" />
      </Stack.Protected>
    </Stack>
  );
}
