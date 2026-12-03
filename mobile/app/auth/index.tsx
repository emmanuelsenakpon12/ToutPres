import { z } from "zod";
import { useState } from "react";
import { useLocalSearchParams, useRouter } from "expo-router";
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { requestVerificationCode, verifyCode } from "../../src/api/client";
import { useSession } from "../../src/auth/SessionContext";
import { tokens } from "../../src/theme/tokens";

const phoneSchema = z
  .string()
  .regex(/^\d{8}$/, "Saisissez les 8 chiffres du numéro.");
const codeSchema = z
  .string()
  .regex(/^\d{6}$/, "Saisissez le code à 6 chiffres.");

export default function AuthScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{
    phone?: string;
    role?: string;
    step?: string;
  }>();
  const { saveSession } = useSession();
  // Arrivée depuis l'inscription : le code vient d'être envoyé, on saisit directement le code.
  const [phone, setPhone] = useState(() => params.phone ?? "");
  const [role, setRole] = useState<"client" | "provider">(() =>
    params.role === "provider" ? "provider" : "client",
  );
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"phone" | "code">(() =>
    params.step === "code" && params.phone ? "code" : "phone",
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const phoneNumber = `+229${phone}`;

  async function sendCode() {
    const parsedPhone = phoneSchema.safeParse(phone);
    if (!parsedPhone.success) {
      setError(parsedPhone.error.issues[0]?.message ?? "Numéro invalide.");
      return;
    }

    setBusy(true);
    setError("");
    try {
      await requestVerificationCode(phoneNumber, role);
      setStep("code");
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Impossible d’envoyer le code.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function confirmCode() {
    const parsedCode = codeSchema.safeParse(code);
    if (!parsedCode.success) {
      setError(parsedCode.error.issues[0]?.message ?? "Code invalide.");
      return;
    }

    setBusy(true);
    setError("");
    try {
      const verifiedSession = await verifyCode(phoneNumber, code, role);
      await saveSession(verifiedSession);
      router.replace("/");
    } catch (verificationError) {
      setError(
        verificationError instanceof Error
          ? verificationError.message
          : "La connexion a échoué. Vérifiez le code.",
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
      <Text style={styles.title}>
        {step === "phone" ? "Bienvenue sur ToutPrès" : "Vérifiez votre numéro"}
      </Text>
      <Text style={styles.subtitle}>
        {step === "phone"
          ? "Un code à usage unique vous sera envoyé par SMS."
          : `Saisissez le code envoyé au ${phoneNumber}.`}
      </Text>

      {step === "phone" ? (
        <>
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
            <RoleButton
              label="Client"
              selected={role === "client"}
              onPress={() => setRole("client")}
            />
            <RoleButton
              label="Prestataire"
              selected={role === "provider"}
              onPress={() => setRole("provider")}
            />
          </View>

          <ActionButton
            label={busy ? "Envoi en cours…" : "Recevoir un code"}
            disabled={busy}
            onPress={sendCode}
          />
          <Pressable
            accessibilityRole="button"
            onPress={() => router.push("/inscription")}
            style={styles.backButton}
          >
            <Text style={styles.backButtonText}>
              Pas encore de compte ? Créer un compte
            </Text>
          </Pressable>
        </>
      ) : (
        <>
          <View style={styles.field}>
            <Text style={styles.label}>Code de vérification</Text>
            <TextInput
              accessibilityLabel="Code de vérification"
              autoComplete="one-time-code"
              keyboardType="number-pad"
              maxLength={6}
              onChangeText={(value) => setCode(value.replace(/\D/g, ""))}
              placeholder="000000"
              placeholderTextColor={tokens.color.text.secondary}
              style={styles.codeInput}
              value={code}
            />
          </View>
          <ActionButton
            label={busy ? "Vérification…" : "Confirmer"}
            disabled={busy}
            onPress={confirmCode}
          />
          <Pressable
            accessibilityRole="button"
            onPress={() => {
              setStep("phone");
              setCode("");
              setError("");
            }}
            style={styles.backButton}
          >
            <Text style={styles.backButtonText}>Modifier le numéro</Text>
          </Pressable>
        </>
      )}

      {error ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {error}
        </Text>
      ) : null}
    </ScrollView>
  );
}

function RoleButton({
  label,
  selected,
  onPress,
}: {
  label: string;
  selected: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityState={{ selected }}
      onPress={onPress}
      style={[styles.roleButton, selected && styles.roleButtonSelected]}
    >
      <Text style={[styles.roleText, selected && styles.roleTextSelected]}>
        {label}
      </Text>
    </Pressable>
  );
}

function ActionButton({
  label,
  disabled,
  onPress,
}: {
  label: string;
  disabled: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled, busy: disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.primaryButton,
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
    >
      <Text style={styles.primaryButtonText}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  content: {
    flexGrow: 1,
    padding: tokens.spacing[6],
    gap: tokens.spacing[4],
  },
  title: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.title,
    fontWeight: "700",
    lineHeight: tokens.typography.lineHeight.title,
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
    fontSize: tokens.typography.size.body,
    fontWeight: "600",
  },
  phoneInput: {
    minHeight: tokens.touchTarget.minimum,
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: tokens.color.surface.primary,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.small,
    borderWidth: 1,
    paddingHorizontal: tokens.spacing[3],
  },
  prefix: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    marginRight: tokens.spacing[2],
  },
  inputText: {
    flex: 1,
    minHeight: tokens.touchTarget.minimum,
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  codeInput: {
    minHeight: tokens.touchTarget.minimum,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.small,
    borderWidth: 1,
    backgroundColor: tokens.color.surface.primary,
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    letterSpacing: tokens.spacing[2],
    paddingHorizontal: tokens.spacing[3],
  },
  roleRow: { flexDirection: "row", gap: tokens.spacing[3] },
  roleButton: {
    minHeight: tokens.touchTarget.minimum,
    flex: 1,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.small,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: tokens.color.surface.primary,
  },
  roleButtonSelected: {
    borderColor: tokens.color.brand.navy,
    backgroundColor: tokens.color.surface.canvas,
  },
  roleText: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  roleTextSelected: {
    color: tokens.color.brand.navy,
    fontWeight: "700",
  },
  primaryButton: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.medium,
    backgroundColor: tokens.color.brand.navy,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: tokens.spacing[4],
    marginTop: tokens.spacing[2],
  },
  primaryButtonText: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  backButton: {
    minHeight: tokens.touchTarget.minimum,
    alignItems: "center",
    justifyContent: "center",
  },
  backButtonText: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "600",
  },
  error: {
    color: tokens.color.status.error,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  disabled: { opacity: 0.6 },
  pressed: { opacity: 0.75 },
});
