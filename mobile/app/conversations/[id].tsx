import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Stack, useLocalSearchParams } from "expo-router";
import { useState } from "react";
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { fetchMessages, sendMessage } from "../../src/api/client";
import { useSession } from "../../src/auth/SessionContext";
import { tokens } from "../../src/theme/tokens";

export default function ConversationDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const conversationId = Number(id);
  const { session } = useSession();
  const queryClient = useQueryClient();
  const [body, setBody] = useState("");
  const messagesQuery = useQuery({
    queryKey: ["messages", conversationId],
    queryFn: () => fetchMessages(conversationId, session!.tokens.access),
    enabled:
      Boolean(session) &&
      Number.isInteger(conversationId) &&
      conversationId > 0,
  });
  const sendMutation = useMutation({
    mutationFn: () => {
      if (!session) throw new Error("Connectez-vous pour envoyer un message.");
      return sendMessage(conversationId, body, session.tokens.access);
    },
    onSuccess: async () => {
      setBody("");
      await queryClient.invalidateQueries({
        queryKey: ["messages", conversationId],
      });
    },
  });

  function submit() {
    if (!body.trim() || sendMutation.isPending) return;
    sendMutation.mutate();
  }

  if (!session) {
    return (
      <Info text="Connectez-vous pour accéder à cette conversation." error />
    );
  }

  return (
    <>
      <Stack.Screen options={{ title: "Conversation" }} />
      <KeyboardAvoidingView
        style={styles.screen}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        keyboardVerticalOffset={tokens.touchTarget.minimum}
      >
        <ScrollView
          contentContainerStyle={styles.messages}
          keyboardShouldPersistTaps="handled"
        >
          {messagesQuery.isLoading ? (
            <Info text="Chargement des messages…" />
          ) : messagesQuery.isError ? (
            <Info text={messagesQuery.error.message} error />
          ) : messagesQuery.data?.length ? (
            messagesQuery.data.map((message) => (
              <View
                key={message.id}
                style={[
                  styles.message,
                  message.kind !== "text" && styles.systemMessage,
                ]}
              >
                <Text style={styles.sender}>{message.sender_name}</Text>
                <Text style={styles.messageBody}>{message.body}</Text>
                {message.kind === "payment_link" ? (
                  <Text style={styles.systemHint}>
                    Lien de paiement de démonstration — aucun paiement réel.
                  </Text>
                ) : null}
                <Text style={styles.time}>
                  {new Date(message.created_at).toLocaleString("fr-FR")}
                </Text>
              </View>
            ))
          ) : (
            <Info text="Envoyez un message pour organiser la prestation." />
          )}
        </ScrollView>
        {sendMutation.error ? (
          <Info text={sendMutation.error.message} error />
        ) : null}
        <View style={styles.composer}>
          <TextInput
            accessibilityLabel="Votre message"
            placeholder="Écrire un message"
            placeholderTextColor={tokens.color.text.secondary}
            value={body}
            onChangeText={setBody}
            maxLength={2000}
            multiline
            style={styles.input}
          />
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Envoyer le message"
            accessibilityState={{
              disabled: sendMutation.isPending || !body.trim(),
              busy: sendMutation.isPending,
            }}
            disabled={sendMutation.isPending || !body.trim()}
            onPress={submit}
            style={({ pressed }) => [
              styles.sendButton,
              pressed && styles.pressed,
              (sendMutation.isPending || !body.trim()) && styles.disabled,
            ]}
          >
            <Text style={styles.sendButtonText}>
              {sendMutation.isPending ? "Envoi…" : "Envoyer"}
            </Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </>
  );
}

function Info({ text, error = false }: { text: string; error?: boolean }) {
  return (
    <Text
      accessibilityRole={error ? "alert" : "text"}
      style={error ? styles.error : styles.empty}
    >
      {text}
    </Text>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  messages: {
    flexGrow: 1,
    padding: tokens.spacing[4],
    gap: tokens.spacing[3],
  },
  empty: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    padding: tokens.spacing[4],
  },
  error: {
    color: tokens.color.status.error,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    padding: tokens.spacing[4],
  },
  message: {
    alignSelf: "flex-start",
    maxWidth: "90%",
    backgroundColor: tokens.color.surface.primary,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.medium,
    padding: tokens.spacing[3],
    gap: tokens.spacing[1],
  },
  systemMessage: {
    alignSelf: "stretch",
    backgroundColor: tokens.color.surface.canvas,
  },
  sender: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
    fontWeight: "700",
  },
  messageBody: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  systemHint: {
    color: tokens.color.status.warning,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  time: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  composer: {
    flexDirection: "row",
    alignItems: "flex-end",
    padding: tokens.spacing[3],
    gap: tokens.spacing[2],
    backgroundColor: tokens.color.surface.primary,
    borderTopWidth: 1,
    borderColor: tokens.color.border.default,
  },
  input: {
    flex: 1,
    minHeight: tokens.touchTarget.minimum,
    maxHeight: tokens.layout.multilineFieldMinHeight,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.small,
    padding: tokens.spacing[3],
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  sendButton: {
    minHeight: tokens.touchTarget.minimum,
    justifyContent: "center",
    borderRadius: tokens.radius.small,
    backgroundColor: tokens.color.brand.navy,
    paddingHorizontal: tokens.spacing[3],
  },
  sendButtonText: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  pressed: { opacity: 0.75 },
  disabled: { opacity: 0.6 },
});
