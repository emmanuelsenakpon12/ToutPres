import { useQuery } from "@tanstack/react-query";
import { Link } from "expo-router";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { fetchConversations } from "../../src/api/client";
import { useSession } from "../../src/auth/SessionContext";
import { tokens } from "../../src/theme/tokens";

export default function ConversationsScreen() {
  const { session, isLoading } = useSession();
  const conversationsQuery = useQuery({
    queryKey: ["conversations"],
    queryFn: () => fetchConversations(session!.tokens.access),
    enabled: Boolean(session),
  });

  if (isLoading) return <Info text="Chargement de votre session…" />;
  if (!session) {
    return (
      <View style={styles.centered}>
        <Info text="Connectez-vous pour accéder à vos messages." />
        <Link href="/auth" asChild>
          <ActionButton label="Se connecter" />
        </Link>
      </View>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Text style={styles.title}>Messages</Text>
      {conversationsQuery.isLoading ? (
        <Info text="Chargement des conversations…" />
      ) : conversationsQuery.isError ? (
        <Info text={conversationsQuery.error.message} error />
      ) : conversationsQuery.data?.length ? (
        conversationsQuery.data.map((conversation) => (
          <Link
            key={conversation.id}
            href={`/conversations/${conversation.id}`}
            asChild
          >
            <Pressable
              accessibilityRole="button"
              style={({ pressed }) => [styles.card, pressed && styles.pressed]}
            >
              <Text style={styles.cardTitle}>
                {conversation.counterpart_name}
              </Text>
              <Text style={styles.body}>{conversation.request_title}</Text>
              <Text style={styles.meta}>{conversation.public_area}</Text>
            </Pressable>
          </Link>
        ))
      ) : (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Aucune conversation</Text>
          <Text style={styles.body}>
            Une conversation s’ouvrira après l’acceptation d’une proposition.
          </Text>
        </View>
      )}
    </ScrollView>
  );
}

function ActionButton({ label }: { label: string }) {
  return (
    <View style={styles.button}>
      <Text style={styles.buttonLabel}>{label}</Text>
    </View>
  );
}

function Info({ text, error = false }: { text: string; error?: boolean }) {
  return (
    <Text
      accessibilityRole={error ? "alert" : "text"}
      style={error ? styles.error : styles.body}
    >
      {text}
    </Text>
  );
}

const styles = StyleSheet.create({
  content: {
    flexGrow: 1,
    padding: tokens.spacing[6],
    gap: tokens.spacing[3],
  },
  centered: {
    flex: 1,
    justifyContent: "center",
    padding: tokens.spacing[6],
    gap: tokens.spacing[4],
  },
  title: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.title,
    fontWeight: "700",
  },
  card: {
    backgroundColor: tokens.color.surface.primary,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.medium,
    padding: tokens.spacing[4],
    gap: tokens.spacing[2],
  },
  cardTitle: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "700",
  },
  body: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    lineHeight: tokens.typography.lineHeight.body,
  },
  meta: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  error: {
    color: tokens.color.status.error,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  button: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.medium,
    backgroundColor: tokens.color.brand.navy,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: tokens.spacing[4],
  },
  buttonLabel: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  pressed: { opacity: 0.75 },
});
