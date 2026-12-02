import { z } from "zod";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "expo-router";
import { useState } from "react";
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { createServiceRequest, fetchCategories } from "../../src/api/client";
import { useSession } from "../../src/auth/SessionContext";
import { tokens } from "../../src/theme/tokens";

const requestSchema = z.object({
  category: z.number().int().positive("Choisissez une catégorie."),
  title: z
    .string()
    .trim()
    .min(5, "Le titre doit contenir au moins 5 caractères.")
    .max(120),
  description: z
    .string()
    .trim()
    .min(20, "Décrivez votre besoin en 20 caractères minimum.")
    .max(2000),
  publicArea: z
    .string()
    .trim()
    .min(2, "Indiquez votre quartier ou votre ville.")
    .max(120),
});

export default function NewRequestScreen() {
  const { session, isLoading: isSessionLoading, storageError } = useSession();
  const categoriesQuery = useQuery({
    queryKey: ["categories"],
    queryFn: fetchCategories,
  });
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [publicArea, setPublicArea] = useState("");
  const [categoryId, setCategoryId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const createRequest = useMutation({
    mutationFn: (input: z.infer<typeof requestSchema>) => {
      if (!session) {
        throw new Error("Connectez-vous pour publier une demande.");
      }
      return createServiceRequest(input, session.tokens.access);
    },
    onSuccess: () => {
      setSuccess("Votre demande a bien été publiée.");
      setError("");
    },
  });

  function submit() {
    if (categoryId === null) {
      setError("Choisissez une catégorie.");
      return;
    }
    const result = requestSchema.safeParse({
      category: categoryId,
      title,
      description,
      publicArea,
    });
    if (!result.success) {
      setError(
        result.error.issues[0]?.message ?? "Vérifiez les informations saisies.",
      );
      return;
    }
    setError("");
    setSuccess("");
    createRequest.mutate(result.data);
  }

  return (
    <ScrollView
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <Text style={styles.title}>Décrivez le service recherché</Text>
      <Text style={styles.description}>
        Votre adresse précise ne sera pas visible publiquement.
      </Text>

      <View style={styles.field}>
        <Text style={styles.label}>Catégorie</Text>
        {categoriesQuery.isLoading ? (
          <Text style={styles.hint}>Chargement des catégories…</Text>
        ) : categoriesQuery.isError ? (
          <Text accessibilityRole="alert" style={styles.error}>
            {categoriesQuery.error.message}
          </Text>
        ) : categoriesQuery.data?.length ? (
          <View style={styles.categoryList}>
            {categoriesQuery.data.map((category) => (
              <Pressable
                accessibilityRole="radio"
                accessibilityState={{ selected: categoryId === category.id }}
                key={category.id}
                onPress={() => setCategoryId(category.id)}
                style={[
                  styles.categoryChoice,
                  categoryId === category.id && styles.categoryChoiceSelected,
                ]}
              >
                <Text style={styles.categoryChoiceText}>{category.name}</Text>
              </Pressable>
            ))}
          </View>
        ) : (
          <Text style={styles.hint}>Aucune catégorie n’est disponible.</Text>
        )}
      </View>

      <Field
        label="Service"
        value={title}
        onChangeText={setTitle}
        placeholder="Ex. Réparer un robinet"
        maxLength={120}
      />
      <Field
        label="Détails du besoin"
        value={description}
        onChangeText={setDescription}
        placeholder="Expliquez ce qu’il faut faire et vos disponibilités."
        multiline
        maxLength={2000}
      />
      <Field
        label="Ville ou quartier"
        value={publicArea}
        onChangeText={setPublicArea}
        placeholder="Ex. Cotonou, Fidjrossè"
        maxLength={120}
      />

      {storageError ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {storageError}
        </Text>
      ) : null}
      {error || createRequest.error ? (
        <Text accessibilityRole="alert" style={styles.error}>
          {error || createRequest.error?.message}
        </Text>
      ) : null}
      {success ? (
        <Text accessibilityRole="alert" style={styles.success}>
          {success}
        </Text>
      ) : null}

      {!session && !isSessionLoading ? (
        <Link href="/auth" asChild>
          <Pressable
            accessibilityRole="button"
            style={({ pressed }) => [styles.button, pressed && styles.pressed]}
          >
            <Text style={styles.buttonText}>Se connecter pour continuer</Text>
          </Pressable>
        </Link>
      ) : (
        <Pressable
          accessibilityRole="button"
          accessibilityState={{ busy: createRequest.isPending }}
          disabled={
            isSessionLoading ||
            createRequest.isPending ||
            session?.user.role !== "client"
          }
          onPress={submit}
          style={({ pressed }) => [
            styles.button,
            pressed && styles.pressed,
            createRequest.isPending && styles.disabled,
          ]}
        >
          <Text style={styles.buttonText}>
            {createRequest.isPending ? "Publication…" : "Publier la demande"}
          </Text>
        </Pressable>
      )}
      {session?.user.role === "provider" ? (
        <Text style={styles.hint}>
          Un compte prestataire ne peut pas publier une demande client.
        </Text>
      ) : null}
    </ScrollView>
  );
}

type FieldProps = {
  label: string;
  value: string;
  onChangeText: (value: string) => void;
  placeholder: string;
  multiline?: boolean;
  maxLength: number;
};

function Field({ label, multiline = false, ...props }: FieldProps) {
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        {...props}
        accessibilityLabel={label}
        placeholderTextColor={tokens.color.text.secondary}
        multiline={multiline}
        textAlignVertical={multiline ? "top" : "center"}
        style={[styles.input, multiline && styles.multiline]}
      />
    </View>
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
    lineHeight: tokens.typography.lineHeight.title,
    fontWeight: "700",
  },
  description: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    lineHeight: tokens.typography.lineHeight.body,
  },
  field: {
    gap: tokens.spacing[2],
  },
  categoryList: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: tokens.spacing[2],
  },
  categoryChoice: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.pill,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    backgroundColor: tokens.color.surface.primary,
    justifyContent: "center",
    paddingHorizontal: tokens.spacing[3],
  },
  categoryChoiceSelected: {
    borderColor: tokens.color.brand.navy,
    backgroundColor: tokens.color.surface.canvas,
  },
  categoryChoiceText: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  hint: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  label: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "600",
  },
  input: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.small,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    backgroundColor: tokens.color.surface.primary,
    color: tokens.color.text.primary,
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
  success: {
    color: tokens.color.status.success,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  button: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.medium,
    backgroundColor: tokens.color.brand.navy,
    alignItems: "center",
    justifyContent: "center",
    marginTop: tokens.spacing[2],
  },
  buttonText: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  pressed: {
    opacity: 0.75,
  },
  disabled: {
    opacity: 0.6,
  },
});
