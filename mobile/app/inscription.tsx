import { useLocalSearchParams, useRouter } from "expo-router";
import { useState } from "react";
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { z } from "zod";

import { requestVerificationCode } from "../src/api/client";
import { ButtonLink, Button } from "../src/ui/Button";
import { tokens } from "../src/theme/tokens";

const phoneSchema = z
  .string()
  .regex(/^\d{8}$/, "Saisissez les 8 chiffres du numéro.");

type Role = "client" | "provider";

const roleDescriptions: Record<Role, string> = {
  client: "Publiez une demande et choisissez le prestataire qui vous convient.",
  provider: "Recevez des demandes près de chez vous et proposez vos services.",
};

export default function InscriptionScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ role?: string }>();
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState<Role>(
    params.role === "provider" ? "provider" : "client",
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function createAccount() {
    const parsedPhone = phoneSchema.safeParse(phone);
    if (!parsedPhone.success) {
      setError(parsedPhone.error.issues[0]?.message ?? "Numéro invalide.");
      return;
    }

    setBusy(true);
    setError("");
    try {
      await requestVerificationCode(`+229${phone}`, role);
      router.push({
        pathname: "/auth",
        params: { phone, role, step: "code" },
      });
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Impossible de créer le compte.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <Text style={styles.title}>Créer votre compte</Text>
      <Text style={styles.subtitle}>
        Quelques secondes suffisent : nous vous enverrons un code par SMS pour
        confirmer votre numéro.
      </Text>

      <View style={styles.field}>
        <Text style={styles.label}>Numéro de téléphone</Text>
        <View style={styles.phoneInput}>
          <Text style={styles.prefix}>+229</Text>
          <TextInput
            accessibilityLabel="Numéro de téléphone"
            autoComplete="tel-national"
            keyboardType="phone-pad"
            maxLength={8}
            onChangeText={(value) => setPhone(value.replace(/\D/g, ""))}
            placeholder="01 23 45 67"
            placeholderTextColor={tokens.color.text.secondary}
            style={styles.inputText}
            value={phone}
          />
        </View>
      </View>

      <Text style={styles.label}>Je suis</Text>
      <View style={styles.roleRow}>
        {(["client", "provider"] as const).map((option) => {
          const selected = role === option;
          return (
            <Pressable
              key={option}
              accessibilityRole="radio"
              accessibilityState={{ selected }}
              onPress={() => setRole(option)}
              style={[styles.roleCard, selected && styles.roleCardSelected]}
            >
              <Text
                style={[styles.roleTitle, selected && styles.roleTextSelected]}
              >
                {option === "client" ? "Client" : "Prestataire"}
              </Text>
              <Text style={styles.roleHint}>{roleDescriptions[option]}</Text>
            </Pressable>
          );
        })}
      </View>

      <Button
        label={busy ? "Envoi en cours…" : "Recevoir mon code"}
        disabled={busy}
        onPress={createAccount}
      />

      {error ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {error}
        </Text>
      ) : null}

      <View style={styles.footer}>
        <Text style={styles.footerText}>Vous avez déjà un compte ?</Text>
        <ButtonLink href="/auth" label="Se connecter" />
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: {
    padding: tokens.spacing[6],
    gap: tokens.spacing[4],
    backgroundColor: tokens.color.surface.canvas,
    flexGrow: 1,
  },
  title: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.title,
    fontWeight: "800",
  },
  subtitle: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    lineHeight: tokens.typography.lineHeight.body,
  },
  field: { gap: tokens.spacing[2] },
  label: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
    fontWeight: "700",
  },
  phoneInput: {
    minHeight: tokens.touchTarget.minimum,
    flexDirection: "row",
    alignItems: "center",
    borderRadius: tokens.radius.medium,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    backgroundColor: tokens.color.surface.primary,
    paddingHorizontal: tokens.spacing[3],
    gap: tokens.spacing[2],
  },
  prefix: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  inputText: {
    flex: 1,
    minHeight: tokens.touchTarget.minimum,
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  roleRow: { gap: tokens.spacing[3] },
  roleCard: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.medium,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    backgroundColor: tokens.color.surface.primary,
    padding: tokens.spacing[4],
    gap: tokens.spacing[1],
  },
  roleCardSelected: {
    borderColor: tokens.color.brand.navy,
    borderWidth: 2,
  },
  roleTitle: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  roleTextSelected: { color: tokens.color.brand.navy },
  roleHint: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
    lineHeight: tokens.typography.lineHeight.body - 4,
  },
  error: {
    color: tokens.color.status.error,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  footer: {
    marginTop: tokens.spacing[4],
    gap: tokens.spacing[2],
    alignItems: "stretch",
  },
  footerText: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    textAlign: "center",
  },
});
