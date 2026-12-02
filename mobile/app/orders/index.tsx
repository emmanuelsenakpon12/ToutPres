import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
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

import {
  cancelOrder,
  confirmOrder,
  createReview,
  fetchOrders,
  fetchReviews,
  issueStartCode,
  openOrderDispute,
  simulatePaymentSuccess,
  startOrder,
  startPayment,
  type Order,
} from "../../src/api/client";
import { useSession } from "../../src/auth/SessionContext";
import { tokens } from "../../src/theme/tokens";
import {
  formatStartCodeForDisplay,
  isValidStartCode,
  normalizeStartCodeInput,
} from "../../src/orders/startCode";

export default function OrdersScreen() {
  const { session, isLoading } = useSession();
  const ordersQuery = useQuery({
    queryKey: ["orders"],
    queryFn: () => fetchOrders(session!.tokens.access),
    enabled: Boolean(session),
  });

  if (isLoading) return <Info text="Chargement de votre session…" />;
  if (!session) {
    return (
      <View style={styles.centered}>
        <Info text="Connectez-vous pour consulter vos commandes." />
        <Link href="/auth" asChild>
          <ActionButton label="Se connecter" />
        </Link>
      </View>
    );
  }

  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Text style={styles.title}>Mes commandes</Text>
      {ordersQuery.isLoading ? (
        <Info text="Chargement de vos commandes…" />
      ) : ordersQuery.isError ? (
        <Info text={ordersQuery.error.message} error />
      ) : ordersQuery.data?.length ? (
        ordersQuery.data.map((order) => (
          <OrderCard
            key={order.id}
            order={order}
            accessToken={session.tokens.access}
            isClient={session.user.role === "client"}
          />
        ))
      ) : (
        <View style={styles.card}>
          <Text style={styles.cardTitle}>Aucune commande</Text>
          <Text style={styles.body}>
            Une commande apparaîtra ici après l’acceptation d’une proposition.
          </Text>
          <Link href="/requests" asChild>
            <ActionButton label="Voir les demandes" />
          </Link>
        </View>
      )}
    </ScrollView>
  );
}

function OrderCard({
  order,
  accessToken,
  isClient,
}: {
  order: Order;
  accessToken: string;
  isClient: boolean;
}) {
  const queryClient = useQueryClient();
  const [attemptId, setAttemptId] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [startCodeInput, setStartCodeInput] = useState("");
  const [revealedStartCode, setRevealedStartCode] = useState("");
  const [disputeReason, setDisputeReason] = useState("");
  const [disputeFormVisible, setDisputeFormVisible] = useState(false);
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewComment, setReviewComment] = useState("");
  const reviewsQuery = useQuery({
    queryKey: ["reviews", order.id],
    queryFn: () => fetchReviews(order.id, accessToken),
    enabled: order.status === "payout_sent",
  });

  const refreshOrders = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["orders"] }),
      queryClient.invalidateQueries({ queryKey: ["requests"] }),
      queryClient.invalidateQueries({ queryKey: ["conversations"] }),
    ]);
  };
  const paymentMutation = useMutation({
    mutationFn: () => startPayment(order.id, accessToken),
    onSuccess: (attempt) => {
      setAttemptId(attempt.id);
      setNotice("Lien de test créé. Aucun paiement réel ne sera effectué.");
      setError("");
      void queryClient.invalidateQueries({ queryKey: ["conversations"] });
    },
    onError: (reason) => setError(reason.message),
  });
  const simulateMutation = useMutation({
    mutationFn: () => simulatePaymentSuccess(attemptId, accessToken),
    onSuccess: async () => {
      setNotice("Paiement simulé confirmé. La prestation peut commencer.");
      setError("");
      setAttemptId("");
      await refreshOrders();
    },
    onError: (reason) => setError(reason.message),
  });
  const issueCodeMutation = useMutation({
    mutationFn: () => issueStartCode(order.id, accessToken),
    onSuccess: (result) => {
      setRevealedStartCode(result.start_code);
      setNotice(
        "Code généré. Communiquez-le au prestataire à son arrivée. Il ne sera plus affiché après.",
      );
      setError("");
    },
    onError: (reason) => setError(reason.message),
  });
  const startMutation = useMutation({
    mutationFn: () => startOrder(order.id, startCodeInput, accessToken),
    onSuccess: async () => {
      setStartCodeInput("");
      setNotice("Prestation démarrée. Le client a 72 heures pour confirmer la fin.");
      setError("");
      await refreshOrders();
    },
    onError: (reason) => {
      setStartCodeInput("");
      setError(reason.message);
    },
  });
  const confirmMutation = useMutation({
    mutationFn: () => confirmOrder(order.id, accessToken),
    onSuccess: async () => {
      setNotice("Prestation confirmée. Le reversement simulé est en attente.");
      setError("");
      await refreshOrders();
    },
    onError: (reason) => setError(reason.message),
  });
  const cancelMutation = useMutation({
    mutationFn: () => cancelOrder(order.id, accessToken),
    onSuccess: async () => {
      setNotice("La commande a été annulée.");
      setError("");
      await refreshOrders();
    },
    onError: (reason) => setError(reason.message),
  });
  const disputeMutation = useMutation({
    mutationFn: () => openOrderDispute(order.id, disputeReason, accessToken),
    onSuccess: async () => {
      setNotice("Le litige est ouvert. Les fonds restent bloqués.");
      setError("");
      setDisputeFormVisible(false);
      await refreshOrders();
    },
    onError: (reason) => setError(reason.message),
  });
  const reviewMutation = useMutation({
    mutationFn: () =>
      createReview(
        order.id,
        { rating: reviewRating, comment: reviewComment },
        accessToken,
      ),
    onSuccess: async () => {
      setNotice("Merci, votre avis a été enregistré.");
      setError("");
      await queryClient.invalidateQueries({ queryKey: ["reviews", order.id] });
    },
    onError: (reason) => setError(reason.message),
  });

  return (
    <View style={styles.card}>
      <Text style={styles.cardTitle}>{order.request_title}</Text>
      <Text style={styles.price}>{formatXof(order.amount_xof)}</Text>
      <Text style={styles.status}>{orderStatusLabel(order.status)}</Text>
      <Text style={styles.body}>
        Montant actuellement retenu : {formatXof(order.held_balance_xof)}
      </Text>
      {order.status === "awaiting_payment" && isClient ? (
        <ActionButton
          label={
            paymentMutation.isPending
              ? "Préparation…"
              : "Créer un lien de paiement de test"
          }
          onPress={() => paymentMutation.mutate()}
          disabled={paymentMutation.isPending}
        />
      ) : null}
      {attemptId ? (
        <ActionButton
          label={
            simulateMutation.isPending ? "Confirmation…" : "Simuler le paiement"
          }
          onPress={() => simulateMutation.mutate()}
          disabled={simulateMutation.isPending}
        />
      ) : null}
      {order.status === "paid_held" && isClient ? (
        revealedStartCode ? (
          <View style={styles.codeBox} accessibilityRole="text">
            <Text style={styles.codeLabel}>Votre code de démarrage</Text>
            <Text
              selectable
              accessibilityLabel={`Code de démarrage : ${formatStartCodeForDisplay(revealedStartCode)}`}
              style={styles.codeValue}
            >
              {formatStartCodeForDisplay(revealedStartCode)}
            </Text>
          </View>
        ) : (
          <ActionButton
            label={
              issueCodeMutation.isPending
                ? "Génération…"
                : "Afficher mon code de démarrage"
            }
            onPress={() => issueCodeMutation.mutate()}
            disabled={issueCodeMutation.isPending}
          />
        )
      ) : null}
      {order.status === "paid_held" && !isClient ? (
        <View style={styles.form}>
          <Text style={styles.body}>
            Demandez le code à 4 chiffres au client à votre arrivée.
          </Text>
          <TextInput
            accessibilityLabel="Code de démarrage à 4 chiffres"
            keyboardType="number-pad"
            maxLength={4}
            value={startCodeInput}
            onChangeText={(value) =>
              setStartCodeInput(normalizeStartCodeInput(value))
            }
            placeholder="0000"
            placeholderTextColor={tokens.color.text.secondary}
            style={styles.codeInput}
          />
          <ActionButton
            label={
              startMutation.isPending
                ? "Vérification…"
                : "Démarrer la prestation"
            }
            onPress={() => startMutation.mutate()}
            disabled={
              startMutation.isPending || !isValidStartCode(startCodeInput)
            }
          />
        </View>
      ) : null}
      {order.status === "started" && isClient ? (
        <ActionButton
          label={
            confirmMutation.isPending
              ? "Envoi…"
              : "Confirmer la prestation terminée"
          }
          onPress={() => confirmMutation.mutate()}
          disabled={confirmMutation.isPending}
        />
      ) : null}
      {["awaiting_payment", "paid_held"].includes(order.status) ? (
        <ActionButton
          label={
            cancelMutation.isPending ? "Annulation…" : "Annuler la commande"
          }
          onPress={() => cancelMutation.mutate()}
          disabled={cancelMutation.isPending}
          secondary
        />
      ) : null}
      {["paid_held", "started"].includes(order.status) ? (
        disputeFormVisible ? (
          <View style={styles.form}>
            <TextInput
              accessibilityLabel="Motif du litige"
              placeholder="Décrivez le problème rencontré"
              placeholderTextColor={tokens.color.text.secondary}
              value={disputeReason}
              onChangeText={setDisputeReason}
              maxLength={1000}
              multiline
              style={styles.input}
            />
            <ActionButton
              label={
                disputeMutation.isPending ? "Ouverture…" : "Confirmer le litige"
              }
              onPress={() => {
                if (disputeReason.trim().length < 5) {
                  setError("Décrivez le motif du litige en quelques mots.");
                  return;
                }
                setError("");
                disputeMutation.mutate();
              }}
              disabled={disputeMutation.isPending}
              secondary
            />
          </View>
        ) : (
          <ActionButton
            label="Signaler un problème"
            onPress={() => setDisputeFormVisible(true)}
            secondary
          />
        )
      ) : null}
      {order.status === "payout_sent" ? (
        reviewsQuery.isLoading ? (
          <Info text="Chargement des avis…" />
        ) : reviewsQuery.isError ? (
          <Info text={reviewsQuery.error.message} error />
        ) : reviewsQuery.data?.some((review) => review.is_mine) ? (
          <Info text="Votre avis a été publié. Merci pour votre retour." />
        ) : (
          <View style={styles.form}>
            <Text style={styles.body}>Votre avis sur la prestation</Text>
            <View style={styles.ratingRow}>
              {[1, 2, 3, 4, 5].map((rating) => (
                <Pressable
                  key={rating}
                  accessibilityRole="button"
                  accessibilityLabel={`Note ${rating} sur 5`}
                  accessibilityState={{ selected: rating === reviewRating }}
                  onPress={() => setReviewRating(rating)}
                  style={[
                    styles.ratingChoice,
                    rating === reviewRating && styles.ratingChoiceSelected,
                  ]}
                >
                  <Text
                    style={[
                      styles.ratingLabel,
                      rating === reviewRating && styles.ratingLabelSelected,
                    ]}
                  >
                    {rating}
                  </Text>
                </Pressable>
              ))}
            </View>
            <TextInput
              accessibilityLabel="Commentaire de l’avis"
              placeholder="Commentaire facultatif"
              placeholderTextColor={tokens.color.text.secondary}
              value={reviewComment}
              onChangeText={setReviewComment}
              maxLength={1000}
              multiline
              style={styles.input}
            />
            <ActionButton
              label={reviewMutation.isPending ? "Envoi…" : "Publier mon avis"}
              onPress={() => reviewMutation.mutate()}
              disabled={reviewMutation.isPending}
            />
          </View>
        )
      ) : null}
      {notice ? <Info text={notice} /> : null}
      {error ? <Info text={error} error /> : null}
      <Link href="/conversations" asChild>
        <Pressable
          accessibilityRole="button"
          style={({ pressed }) => [
            styles.textButton,
            pressed && styles.pressed,
          ]}
        >
          <Text style={styles.textButtonLabel}>Ouvrir les messages</Text>
        </Pressable>
      </Link>
    </View>
  );
}

function ActionButton({
  label,
  onPress,
  disabled = false,
  secondary = false,
}: {
  label: string;
  onPress?: () => void;
  disabled?: boolean;
  secondary?: boolean;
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
        pressed && styles.pressed,
        disabled && styles.disabled,
      ]}
    >
      <Text style={[styles.buttonLabel, secondary && styles.secondaryLabel]}>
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

function formatXof(amount: number) {
  return `${new Intl.NumberFormat("fr-FR").format(amount)} FCFA`;
}

function orderStatusLabel(status: string) {
  const labels: Record<string, string> = {
    awaiting_payment: "En attente de paiement",
    paid_held: "Paiement sécurisé · prestation en attente de démarrage",
    started: "Prestation démarrée · en attente de votre confirmation",
    no_show_review: "Réexamen : prestation non démarrée à la date prévue",
    service_confirmed: "Prestation confirmée",
    payout_pending: "Reversement en attente",
    payout_failed: "Reversement échoué · fonds retenus",
    payout_sent: "Reversement effectué",
    disputed: "Litige ouvert · fonds bloqués",
    partially_refunded: "Remboursement partiel · reversement en attente",
    refunded: "Remboursée",
    cancelled: "Annulée",
  };
  return labels[status] ?? status;
}

const styles = StyleSheet.create({
  codeBox: {
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.medium,
    padding: tokens.spacing[4],
    gap: tokens.spacing[2],
    backgroundColor: tokens.color.surface.primary,
  },
  codeLabel: {
    fontSize: tokens.typography.size.small,
    color: tokens.color.text.secondary,
  },
  codeValue: {
    fontSize: tokens.typography.size.title,
    lineHeight: tokens.typography.lineHeight.title,
    fontWeight: "700",
    color: tokens.color.brand.navy,
    letterSpacing: 4,
  },
  codeInput: {
    minHeight: tokens.touchTarget.minimum,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.small,
    paddingHorizontal: tokens.spacing[4],
    fontSize: tokens.typography.size.title,
    color: tokens.color.text.primary,
    backgroundColor: tokens.color.surface.primary,
    letterSpacing: 4,
  },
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
  form: {
    gap: tokens.spacing[2],
  },
  input: {
    minHeight: tokens.touchTarget.minimum,
    maxHeight: tokens.layout.multilineFieldMinHeight,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.small,
    color: tokens.color.text.primary,
    backgroundColor: tokens.color.surface.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    padding: tokens.spacing[3],
  },
  ratingRow: {
    flexDirection: "row",
    gap: tokens.spacing[2],
  },
  ratingChoice: {
    minWidth: tokens.touchTarget.minimum,
    minHeight: tokens.touchTarget.minimum,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    borderRadius: tokens.radius.small,
    alignItems: "center",
    justifyContent: "center",
  },
  ratingChoiceSelected: {
    backgroundColor: tokens.color.brand.navy,
    borderColor: tokens.color.brand.navy,
  },
  ratingLabel: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  ratingLabelSelected: { color: tokens.color.text.inverse },
  cardTitle: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "700",
  },
  price: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.title,
    fontWeight: "700",
  },
  status: {
    color: tokens.color.status.info,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  body: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    lineHeight: tokens.typography.lineHeight.body,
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
  secondaryLabel: {
    color: tokens.color.brand.navy,
  },
  textButton: {
    minHeight: tokens.touchTarget.minimum,
    justifyContent: "center",
    alignItems: "center",
  },
  textButtonLabel: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  pressed: { opacity: 0.75 },
  disabled: { opacity: 0.6 },
});
