import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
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
  acceptProposal,
  fetchProposals,
  fetchServiceRequests,
  sendProposal,
  type Proposal,
  type ServiceRequest,
} from "../../src/api/client";
import { useSession } from "../../src/auth/SessionContext";
import { ButtonLink } from "../../src/ui/Button";
import { tokens } from "../../src/theme/tokens";

const proposalInputSchema = z.object({
  message: z.string().trim().min(5, "Ajoutez un court message.").max(1000),
  price: z.coerce
    .number()
    .int()
    .positive("Le prix doit être un entier positif."),
});

export default function RequestsScreen() {
  const { session, isLoading, storageError } = useSession();
  const requestsQuery = useQuery({
    queryKey: ["requests", session?.user.role],
    queryFn: () => fetchServiceRequests(session!.tokens.access),
    enabled: Boolean(session),
  });

  if (isLoading) {
    return <Info text="Chargement de votre session…" />;
  }
  if (!session) {
    return (
      <View style={styles.centered}>
        <Text style={styles.body}>
          Connectez-vous pour consulter vos demandes.
        </Text>
        <ButtonLink href="/auth" label="Se connecter" variant="primary" />
      </View>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Text style={styles.title}>
        {session.user.role === "client"
          ? "Mes demandes"
          : "Demandes près de vous"}
      </Text>
      {storageError ? <Info text={storageError} error /> : null}
      {requestsQuery.isLoading ? (
        <Info text="Chargement des demandes…" />
      ) : requestsQuery.isError ? (
        <Info text={requestsQuery.error.message} error />
      ) : requestsQuery.data?.length ? (
        requestsQuery.data.map((serviceRequest) => (
          <RequestCard
            key={serviceRequest.id}
            serviceRequest={serviceRequest}
            isClient={session.user.role === "client"}
            accessToken={session.tokens.access}
          />
        ))
      ) : (
        <View style={styles.emptyCard}>
          <Text style={styles.cardTitle}>Aucune demande pour le moment</Text>
          <Text style={styles.body}>
            {session.user.role === "client"
              ? "Publiez une demande pour recevoir des propositions."
              : "Les nouvelles demandes ouvertes apparaîtront ici."}
          </Text>
          {session.user.role === "client" ? (
            <ButtonLink
              href="/requests/new"
              label="Publier une demande"
              variant="primary"
            />
          ) : null}
        </View>
      )}
    </ScrollView>
  );
}

function RequestCard({
  serviceRequest,
  isClient,
  accessToken,
}: {
  serviceRequest: ServiceRequest;
  isClient: boolean;
  accessToken: string;
}) {
  const proposalsQuery = useQuery({
    queryKey: ["proposals", serviceRequest.id],
    queryFn: () => fetchProposals(serviceRequest.id, accessToken),
    enabled: isClient,
  });

  return (
    <View style={styles.card}>
      <Text style={styles.cardTitle}>{serviceRequest.title}</Text>
      <Text style={styles.body}>{serviceRequest.description}</Text>
      <Text style={styles.meta}>
        {serviceRequest.public_area} ·{" "}
        {requestStatusLabel(serviceRequest.status)}
      </Text>
      {isClient ? (
        proposalsQuery.isLoading ? (
          <Info text="Recherche des propositions…" />
        ) : proposalsQuery.isError ? (
          <Info text={proposalsQuery.error.message} error />
        ) : proposalsQuery.data?.length ? (
          <View style={styles.proposalList}>
            {proposalsQuery.data.map((proposal) => (
              <ProposalOffer
                key={proposal.id}
                proposal={proposal}
                requestStatus={serviceRequest.status}
                accessToken={accessToken}
              />
            ))}
          </View>
        ) : (
          <Text style={styles.meta}>
            Aucune proposition reçue pour l’instant.
          </Text>
        )
      ) : serviceRequest.status === "open" ? (
        <ProposalForm
          serviceRequest={serviceRequest}
          accessToken={accessToken}
        />
      ) : null}
    </View>
  );
}

function ProposalForm({
  serviceRequest,
  accessToken,
}: {
  serviceRequest: ServiceRequest;
  accessToken: string;
}) {
  const queryClient = useQueryClient();
  const [message, setMessage] = useState("");
  const [price, setPrice] = useState("");
  const [validationError, setValidationError] = useState("");
  const proposalMutation = useMutation({
    mutationFn: (input: { message: string; price_xof: number }) =>
      sendProposal(serviceRequest.id, input, accessToken),
    onSuccess: async () => {
      setMessage("");
      setPrice("");
      await queryClient.invalidateQueries({ queryKey: ["requests"] });
    },
  });

  function submit() {
    const result = proposalInputSchema.safeParse({ message, price });
    if (!result.success) {
      setValidationError(
        result.error.issues[0]?.message ?? "Vérifiez votre proposition.",
      );
      return;
    }
    setValidationError("");
    proposalMutation.mutate({
      message: result.data.message,
      price_xof: result.data.price,
    });
  }

  return (
    <View style={styles.form}>
      <Text style={styles.sectionTitle}>Envoyer une proposition</Text>
      <TextInput
        accessibilityLabel="Message de proposition"
        placeholder="Présentez brièvement votre intervention"
        placeholderTextColor={tokens.color.text.secondary}
        value={message}
        onChangeText={setMessage}
        maxLength={1000}
        style={styles.input}
      />
      <TextInput
        accessibilityLabel="Prix proposé en FCFA"
        placeholder="Prix en FCFA"
        placeholderTextColor={tokens.color.text.secondary}
        value={price}
        onChangeText={setPrice}
        keyboardType="number-pad"
        maxLength={10}
        style={styles.input}
      />
      {validationError || proposalMutation.error ? (
        <Info
          text={validationError || proposalMutation.error?.message || ""}
          error
        />
      ) : null}
      {proposalMutation.isSuccess ? (
        <Info text="Votre proposition a été envoyée." />
      ) : null}
      <ActionButton
        label={proposalMutation.isPending ? "Envoi…" : "Proposer un prix"}
        onPress={submit}
        disabled={proposalMutation.isPending}
      />
    </View>
  );
}

function ProposalOffer({
  proposal,
  requestStatus,
  accessToken,
}: {
  proposal: Proposal;
  requestStatus: string;
  accessToken: string;
}) {
  const queryClient = useQueryClient();
  const acceptance = useMutation({
    mutationFn: () => acceptProposal(proposal.id, accessToken),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["requests"] }),
        queryClient.invalidateQueries({ queryKey: ["orders"] }),
        queryClient.invalidateQueries({ queryKey: ["conversations"] }),
      ]);
    },
  });

  return (
    <View style={styles.proposal}>
      <Text style={styles.cardTitle}>{proposal.provider_name}</Text>
      <Text style={styles.body}>{proposal.message}</Text>
      <Text style={styles.price}>{formatXof(proposal.price_xof)}</Text>
      {acceptance.error ? <Info text={acceptance.error.message} error /> : null}
      {proposal.status === "pending" && requestStatus === "open" ? (
        <ActionButton
          label={
            acceptance.isPending ? "Acceptation…" : "Accepter cette proposition"
          }
          onPress={() => acceptance.mutate()}
          disabled={acceptance.isPending}
        />
      ) : (
        <Text style={styles.meta}>
          {proposal.status === "accepted"
            ? "Proposition acceptée"
            : "Proposition clôturée"}
        </Text>
      )}
    </View>
  );
}

function ActionButton({
  label,
  onPress,
  disabled = false,
}: {
  label: string;
  onPress?: () => void;
  disabled?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled, busy: disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
    >
      <Text style={styles.buttonText}>{label}</Text>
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

function formatXof(amount: number) {
  return `${new Intl.NumberFormat("fr-FR").format(amount)} FCFA`;
}

function requestStatusLabel(status: string) {
  if (status === "open") return "Ouverte";
  if (status === "accepted") return "Acceptée";
  if (status === "completed") return "Terminée";
  if (status === "cancelled") return "Annulée";
  return status;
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
  emptyCard: {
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
  proposalList: {
    borderTopWidth: 1,
    borderTopColor: tokens.color.border.default,
  },
  proposal: {
    borderBottomWidth: 1,
    borderBottomColor: tokens.color.border.default,
    paddingVertical: tokens.spacing[3],
    gap: tokens.spacing[2],
  },
  price: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "700",
  },
  form: {
    paddingTop: tokens.spacing[2],
    gap: tokens.spacing[3],
  },
  sectionTitle: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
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
  error: {
    color: tokens.color.status.error,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  button: {
    minHeight: tokens.touchTarget.minimum,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: tokens.color.brand.navy,
    borderRadius: tokens.radius.medium,
    paddingHorizontal: tokens.spacing[4],
  },
  buttonText: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  pressed: { opacity: 0.75 },
  disabled: { opacity: 0.6 },
});
