import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Stack } from "expo-router";
import { useFonts } from "expo-font";
import { useState } from "react";
import { ActivityIndicator, View } from "react-native";

import { SessionProvider } from "../src/auth/SessionContext";
import { tokens } from "../src/theme/tokens";
import InterRegular from "@expo-google-fonts/inter/400Regular/Inter_400Regular.ttf";

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts({
    [tokens.typography.family]: InterRegular,
  });
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: 1, staleTime: 30_000 },
        },
      }),
  );

  if (fontError) {
    throw fontError;
  }
  if (!fontsLoaded) {
    return (
      <View style={{ flex: 1, justifyContent: "center", alignItems: "center" }}>
        <ActivityIndicator color={tokens.color.brand.navy} />
      </View>
    );
  }

  return (
    <SessionProvider>
      <QueryClientProvider client={queryClient}>
        <Stack
          screenOptions={{
            headerStyle: { backgroundColor: tokens.color.brand.navy },
            headerTintColor: tokens.color.text.inverse,
            contentStyle: { backgroundColor: tokens.color.surface.canvas },
            headerTitleStyle: {
              fontFamily: tokens.typography.family,
              fontSize: tokens.typography.size.body,
            },
          }}
        >
          <Stack.Screen name="index" options={{ headerShown: false }} />
          <Stack.Screen name="requests/index" options={{ title: "Demandes" }} />
          <Stack.Screen name="orders/index" options={{ title: "Commandes" }} />
          <Stack.Screen
            name="conversations/index"
            options={{ title: "Messages" }}
          />
          <Stack.Screen name="profile" options={{ title: "Mon profil" }} />
          <Stack.Screen
            name="requests/new"
            options={{ title: "Nouvelle demande" }}
          />
          <Stack.Screen name="auth/index" options={{ title: "Connexion" }} />
          <Stack.Screen name="inscription" options={{ title: "Inscription" }} />
          <Stack.Screen
            name="providers/[id]"
            options={{ title: "Prestataire" }}
          />
        </Stack>
      </QueryClientProvider>
    </SessionProvider>
  );
}
