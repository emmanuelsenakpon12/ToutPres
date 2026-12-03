import { useQuery } from "@tanstack/react-query";
import { useLocalSearchParams } from "expo-router";
import { Star, MapPin } from "lucide-react-native";
import { ScrollView, StyleSheet, Text, View } from "react-native";

import { fetchProviderDetail, type ProviderDetail } from "../../src/api/client";
import { tokens } from "../../src/theme/tokens";

function formatDate(value: string) {
  return new Date(value).toLocaleDateString("fr-FR", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export default function ProviderDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const providerId = Number(id);
  const query = useQuery({
    queryKey: ["provider-detail", providerId],
    queryFn: () => fetchProviderDetail(providerId),
    enabled: Number.isInteger(providerId),
  });

  if (query.isLoading) {
    return <Info text="Chargement de la fiche…" />;
  }
  if (query.isError || !query.data) {
    return (
      <Info
        text={query.error?.message ?? "Ce prestataire n’est pas disponible."}
        error
      />
    );
  }

  const provider = query.data;
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <Header provider={provider} />

      <Card title="À propos">
        <Text style={styles.body}>
          {provider.description ||
            "Ce prestataire n’a pas encore présenté ses services."}
        </Text>
      </Card>

      <Card title={`Réalisations (${provider.completed_jobs_count})`}>
        {provider.realisations.length === 0 ? (
          <Text style={styles.body}>
            Aucune prestation terminée pour le moment.
          </Text>
        ) : (
          provider.realisations.map((item, index) => (
            <View key={`${item.completed_at}-${index}`} style={styles.listItem}>
              <Text style={styles.itemTitle}>{item.category}</Text>
              <Text style={styles.meta}>
                Terminée le {formatDate(item.completed_at)}
              </Text>
            </View>
          ))
        )}
      </Card>

      <Card title="Avis clients">
        {provider.reviews.length === 0 ? (
          <Text style={styles.body}>Pas encore d’avis.</Text>
        ) : (
          provider.reviews.map((review) => (
            <View key={review.id} style={styles.listItem}>
              <View style={styles.stars}>
                {[1, 2, 3, 4, 5].map((value) => (
                  <Star
                    key={value}
                    size={14}
                    color={tokens.color.brand.yellow}
                    fill={
                      value <= review.rating
                        ? tokens.color.brand.yellow
                        : "none"
                    }
                  />
                ))}
              </View>
              {review.comment ? (
                <Text style={styles.body}>{review.comment}</Text>
              ) : null}
              <Text style={styles.meta}>
                {review.author_name} · {formatDate(review.created_at)}
              </Text>
            </View>
          ))
        )}
      </Card>
    </ScrollView>
  );
}

function Header({ provider }: { provider: ProviderDetail }) {
  const ratingLabel =
    provider.rating_average === null
      ? "Pas encore d’avis"
      : `${provider.rating_average.toLocaleString("fr-FR")}/5 · ${provider.rating_count} avis`;
  return (
    <View style={styles.header}>
      <View style={styles.avatar}>
        <Text style={styles.avatarText}>
          {provider.display_name.charAt(0).toLocaleUpperCase("fr")}
        </Text>
      </View>
      <Text style={styles.name}>{provider.display_name}</Text>
      <Text style={styles.category}>
        {provider.categories.map((category) => category.name).join(" · ")}
      </Text>
      <View style={styles.metaRow}>
        <MapPin color={tokens.color.text.secondary} size={14} />
        <Text style={styles.meta}>{provider.public_area}</Text>
      </View>
      <View style={styles.metaRow}>
        <Star
          size={14}
          color={tokens.color.brand.yellow}
          fill={
            provider.rating_average === null
              ? "none"
              : tokens.color.brand.yellow
          }
        />
        <Text style={styles.meta}>{ratingLabel}</Text>
      </View>
    </View>
  );
}

function Card({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <View style={styles.card}>
      <Text style={styles.cardTitle}>{title}</Text>
      {children}
    </View>
  );
}

function Info({ text, error = false }: { text: string; error?: boolean }) {
  return (
    <View style={styles.centered}>
      <Text
        accessibilityRole={error ? "alert" : "text"}
        style={error ? styles.error : styles.body}
      >
        {text}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  content: {
    padding: tokens.spacing[4],
    gap: tokens.spacing[4],
    backgroundColor: tokens.color.surface.canvas,
  },
  centered: { flex: 1, padding: tokens.spacing[6], justifyContent: "center" },
  header: {
    alignItems: "center",
    gap: tokens.spacing[2],
    padding: tokens.spacing[4],
    borderRadius: tokens.radius.large,
    backgroundColor: tokens.color.surface.primary,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
  },
  avatar: {
    width: 64,
    height: 64,
    borderRadius: tokens.radius.pill,
    backgroundColor: tokens.color.brand.navy,
    alignItems: "center",
    justifyContent: "center",
  },
  avatarText: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.title,
    fontWeight: "700",
  },
  name: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.title,
    fontWeight: "800",
    textAlign: "center",
  },
  category: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "600",
    textAlign: "center",
  },
  metaRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: tokens.spacing[1],
  },
  card: {
    padding: tokens.spacing[4],
    gap: tokens.spacing[3],
    borderRadius: tokens.radius.large,
    backgroundColor: tokens.color.surface.primary,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
  },
  cardTitle: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "700",
  },
  listItem: {
    gap: tokens.spacing[1],
    paddingTop: tokens.spacing[2],
    borderTopWidth: 1,
    borderTopColor: tokens.color.border.default,
  },
  itemTitle: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "600",
  },
  stars: { flexDirection: "row", gap: 2 },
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
});
