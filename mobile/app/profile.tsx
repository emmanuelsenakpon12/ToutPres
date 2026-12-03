import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "expo-router";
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

import {
  exportOwnData,
  fetchProviderProfile,
  requestAccountDeletion,
  updateProviderProfile,
} from "../src/api/client";
import { useSession } from "../src/auth/SessionContext";
import { ButtonLink } from "../src/ui/Button";
import { tokens } from "../src/theme/tokens";

const profileSchema = z.object({
  display_name: z.string().trim().min(2, "Indiquez un nom affiché.").max(100),
  description: z.string().trim().max(2000),
  public_area: z.string().trim().max(120),
});

export default function ProfileScreen() {
  const { session, sessions, isLoading, clearSession, switchRole } =
    useSession();
  const router = useRouter();
  const providerProfile = useQuery({
    queryKey: ["provider-profile"],
    queryFn: () => fetchProviderProfile(session!.tokens.access),
    enabled: Boolean(session && session.user.role === "provider"),
  });
  const [exportText, setExportText] = useState("");
  const [confirmDeletion, setConfirmDeletion] = useState(false);
  const exportMutation = useMutation({
    mutationFn: () => {
      if (!session)
        throw new Error("Connectez-vous pour exporter vos données.");
      return exportOwnData(session.tokens.access);
    },
    onSuccess: (data) => setExportText(JSON.stringify(data, null, 2)),
  });
  const deletionMutation = useMutation({
    mutationFn: () => {
      if (!session) throw new Error("Connectez-vous pour continuer.");
      return requestAccountDeletion(session.tokens.access);
    },
    onSuccess: async () => {
      await clearSession();
      router.replace("/");
    },
  });

  if (isLoading) return <Info text="Chargement de votre session…" />;
  if (!session) {
    return (
      <View style={styles.centered}>
        <Info text="Connectez-vous pour gérer votre profil et vos données." />
        <ButtonLink href="/auth" label="Se connecter" variant="primary" />
      </View>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Text style={styles.title}>Mon profil</Text>
      <View style={styles.card}>
        <Text style={styles.label}>Téléphone</Text>
        <Text style={styles.body}>{session.user.phone_number}</Text>
        <Text style={styles.label}>Compte</Text>
        <Text style={styles.body}>
          {session.user.role === "client" ? "Client" : "Prestataire"}
        </Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Changer de compte</Text>
        <Text style={styles.body}>
          Un même numéro peut avoir un compte client et un compte prestataire.
          {sessions[session.user.role === "client" ? "provider" : "client"]
            ? " Les deux comptes sont déjà ouverts sur cet appareil."
            : " Connectez-vous à l’autre compte avec un code SMS."}
        </Text>
        <ActionButton
          label={
            session.user.role === "client"
              ? "Passer en mode prestataire"
              : "Passer en mode client"
          }
          secondary
          onPress={async () => {
            const otherRole =
              session.user.role === "client" ? "provider" : "client";
            if (await switchRole(otherRole)) {
              return;
            }
            router.push({
              pathname: "/auth",
              params: {
                phone: session.user.phone_number.replace("+229", ""),
                role: otherRole,
              },
            });
          }}
        />
      </View>

      {session.user.role === "provider" ? (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Profil prestataire</Text>
          {providerProfile.isLoading ? (
            <Info text="Chargement du profil…" />
          ) : providerProfile.isError ? (
            <Info text={providerProfile.error.message} error />
          ) : providerProfile.data ? (
            <ProviderProfileEditor
              profile={providerProfile.data}
              accessToken={session.tokens.access}
            />
          ) : null}
        </View>
      ) : null}

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Vos données personnelles</Text>
        <Text style={styles.body}>
          Vous pouvez consulter les informations détenues par ToutPrès ou
          demander l’anonymisation de votre compte. Les écritures financières
          nécessaires à la traçabilité sont conservées.
        </Text>
        {exportMutation.error ? (
          <Info text={exportMutation.error.message} error />
        ) : null}
        <ActionButton
          label={
            exportMutation.isPending ? "Préparation…" : "Consulter mon export"
          }
          onPress={() => exportMutation.mutate()}
          disabled={exportMutation.isPending}
          secondary
        />
        {exportText ? (
          <Text selectable style={styles.exportText}>
            {exportText}
          </Text>
        ) : null}
        {deletionMutation.error ? (
          <Info text={deletionMutation.error.message} error />
        ) : null}
        {confirmDeletion ? (
          <View style={styles.confirmBox}>
            <Info text="Cette action désactive le compte et anonymise vos données personnelles. Elle est irréversible." />
            <ActionButton
              label={
                deletionMutation.isPending
                  ? "Suppression…"
                  : "Confirmer la suppression"
              }
              onPress={() => deletionMutation.mutate()}
              disabled={deletionMutation.isPending}
              destructive
            />
            <ActionButton
              label="Garder mon compte"
              onPress={() => setConfirmDeletion(false)}
              secondary
            />
          </View>
        ) : (
          <ActionButton
            label="Demander la suppression de mon compte"
            onPress={() => setConfirmDeletion(true)}
            secondary
          />
        )}
      </View>
      <ActionButton
        label="Se déconnecter"
        onPress={async () => {
          await clearSession();
          router.replace("/");
        }}
        secondary
      />
    </ScrollView>
  );
}

function ProviderProfileEditor({
  profile,
  accessToken,
}: {
  profile: {
    display_name: string;
    description: string;
    public_area: string;
    verification_status: string;
  };
  accessToken: string;
}) {
  const queryClient = useQueryClient();
  const [displayName, setDisplayName] = useState(profile.display_name);
  const [description, setDescription] = useState(profile.description);
  const [publicArea, setPublicArea] = useState(profile.public_area);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const updateMutation = useMutation({
    mutationFn: (input: z.infer<typeof profileSchema>) =>
      updateProviderProfile(input, accessToken),
    onSuccess: async () => {
      setNotice("Votre profil a été mis à jour.");
      setError("");
      await queryClient.invalidateQueries({ queryKey: ["provider-profile"] });
    },
    onError: (reason) => setError(reason.message),
  });

  function saveProfile() {
    const result = profileSchema.safeParse({
      display_name: displayName,
      description,
      public_area: publicArea,
    });
    if (!result.success) {
      setError(
        result.error.issues[0]?.message ??
          "Vérifiez les informations du profil.",
      );
      return;
    }
    updateMutation.mutate(result.data);
  }

  return (
    <>
      <Text style={styles.meta}>
        Vérification : {verificationLabel(profile.verification_status)}
      </Text>
      <Field
        label="Nom affiché"
        value={displayName}
        onChangeText={setDisplayName}
        maxLength={100}
      />
      <Field
        label="Présentation"
        value={description}
        onChangeText={setDescription}
        maxLength={2000}
        multiline
      />
      <Field
        label="Ville ou quartier"
        value={publicArea}
        onChangeText={setPublicArea}
        maxLength={120}
      />
      {error ? <Info text={error} error /> : null}
      {notice ? <Info text={notice} /> : null}
      <ActionButton
        label={updateMutation.isPending ? "Enregistrement…" : "Enregistrer"}
        onPress={saveProfile}
        disabled={updateMutation.isPending}
      />
    </>
  );
}

function Field({
  label,
  value,
  onChangeText,
  maxLength,
  multiline = false,
}: {
  label: string;
  value: string;
  onChangeText: (value: string) => void;
  maxLength: number;
  multiline?: boolean;
}) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        value={value}
        onChangeText={onChangeText}
        maxLength={maxLength}
        multiline={multiline}
        textAlignVertical={multiline ? "top" : "center"}
        style={[styles.input, multiline && styles.multiline]}
      />
    </View>
  );
}

function ActionButton({
  label,
  onPress,
  disabled = false,
  secondary = false,
  destructive = false,
}: {
  label: string;
  onPress?: () => void;
  disabled?: boolean;
  secondary?: boolean;
  destructive?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled, busy: disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        secondary && styles.secondaryButton,
        destructive && styles.destructiveButton,
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
    >
      <Text
        style={[
          styles.buttonLabel,
          secondary && styles.secondaryLabel,
          destructive && styles.destructiveLabel,
        ]}
      >
        {label}
      </Text>
    </Pressable>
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

function verificationLabel(status: string) {
  if (status === "verified") return "Vérifié";
  if (status === "suspended") return "Suspendu";
  return "En attente de vérification";
}

const styles = StyleSheet.create({
  content: {
    flexGrow: 1,
    padding: tokens.spacing[6],
    gap: tokens.spacing[4],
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
    gap: tokens.spacing[3],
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
  label: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  field: { gap: tokens.spacing[2] },
  input: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.small,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    color: tokens.color.text.primary,
    backgroundColor: tokens.color.surface.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    paddingHorizontal: tokens.spacing[3],
  },
  multiline: {
    minHeight: tokens.layout.multilineFieldMinHeight,
    paddingVertical: tokens.spacing[3],
  },
  error: {
    color: tokens.color.status.error,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  exportText: {
    maxHeight: tokens.layout.multilineFieldMinHeight,
    padding: tokens.spacing[2],
    color: tokens.color.text.secondary,
    backgroundColor: tokens.color.surface.canvas,
    fontSize: tokens.typography.size.small,
  },
  confirmBox: { gap: tokens.spacing[2] },
  button: {
    minHeight: tokens.touchTarget.minimum,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: tokens.color.brand.navy,
    borderRadius: tokens.radius.medium,
    paddingHorizontal: tokens.spacing[4],
  },
  buttonLabel: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
    textAlign: "center",
  },
  secondaryButton: {
    borderWidth: 1,
    borderColor: tokens.color.brand.navy,
    backgroundColor: tokens.color.surface.primary,
  },
  secondaryLabel: { color: tokens.color.brand.navy },
  destructiveButton: { backgroundColor: tokens.color.status.error },
  destructiveLabel: { color: tokens.color.text.inverse },
  pressed: { opacity: 0.75 },
  disabled: { opacity: 0.6 },
});
