import {
  Accessibility,
  BookOpen,
  Hammer,
  Leaf,
  MapPin,
  Search,
  Star,
  Truck,
  Wrench,
  Zap,
} from "lucide-react-native";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import heroPhoto from "../assets/hero-photo.jpg";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useMemo, useState } from "react";
import {
  Image,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";

import { fetchProviders } from "../src/api/client";
import { ButtonLink } from "../src/ui/Button";
import { tokens } from "../src/theme/tokens";

const categories = [
  { name: "Plomberie", slug: "plomberie", Icon: Wrench },
  { name: "Électricité", slug: "electricite", Icon: Zap },
  { name: "Ménage", slug: "menage", Icon: Accessibility },
  { name: "Jardinage", slug: "jardinage", Icon: Leaf },
  { name: "Bricolage", slug: "bricolage", Icon: Hammer },
  { name: "Cours", slug: "cours", Icon: BookOpen },
  { name: "Transport", slug: "transport", Icon: Truck },
  { name: "Réparation", slug: "reparation", Icon: Wrench },
];

export default function HomeScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string>();
  const providersQuery = useQuery({
    queryKey: ["providers", selectedCategory],
    queryFn: () => fetchProviders(selectedCategory),
  });
  const filteredCategories = useMemo(
    () =>
      categories.filter(({ name }) =>
        name
          .toLocaleLowerCase("fr")
          .includes(search.trim().toLocaleLowerCase("fr")),
      ),
    [search],
  );

  return (
    <ScrollView
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      accessibilityLabel="Accueil ToutPrès"
    >
      <View
        style={[styles.top, { paddingTop: insets.top + tokens.spacing[3] }]}
      >
        <Text style={styles.brand}>ToutPrès</Text>
        <View style={styles.locationPill}>
          <MapPin color={tokens.color.text.inverse} size={14} />
          <Text style={styles.location}>Bénin · Zone à préciser</Text>
        </View>
      </View>

      <View style={styles.hero}>
        <Image
          source={heroPhoto}
          resizeMode="cover"
          accessibilityLabel="Un client consulte son téléphone pendant qu’un prestataire attend à côté"
          style={styles.heroImage}
        />
        <View style={styles.heroText}>
          <Text style={styles.greeting}>Bonjour, bienvenue</Text>
          <Text style={styles.title}>De quel service avez-vous besoin ?</Text>
        </View>
      </View>

      <View style={styles.searchBox}>
        <Search color={tokens.color.text.secondary} size={tokens.icon.medium} />
        <TextInput
          accessibilityLabel="Rechercher un service"
          placeholder="Ex. plomberie, ménage"
          placeholderTextColor={tokens.color.text.secondary}
          value={search}
          onChangeText={(value) => {
            setSearch(value);
            setSelectedCategory(undefined);
          }}
          style={styles.searchInput}
          returnKeyType="search"
        />
      </View>

      <View style={styles.sectionHeading}>
        <Text style={styles.sectionTitle}>Catégories</Text>
        <Text style={styles.sectionHint}>Services de proximité</Text>
      </View>

      <View style={styles.categoryGrid}>
        {filteredCategories.map(({ name, slug, Icon }) => {
          const active = selectedCategory === slug;
          return (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`Rechercher : ${name}`}
              accessibilityState={{ selected: active }}
              onPress={() => {
                setSearch(name);
                setSelectedCategory(slug);
              }}
              key={name}
              style={({ pressed }) => [
                styles.categoryCard,
                active && styles.categoryCardActive,
                pressed && styles.pressed,
              ]}
            >
              <View
                style={[styles.iconCircle, active && styles.iconCircleActive]}
              >
                <Icon
                  color={
                    active ? tokens.color.text.inverse : tokens.color.brand.navy
                  }
                  size={tokens.icon.medium}
                />
              </View>
              <Text
                style={[
                  styles.categoryText,
                  active && styles.categoryTextActive,
                ]}
              >
                {name}
              </Text>
            </Pressable>
          );
        })}
      </View>

      {filteredCategories.length === 0 && (
        <Text style={styles.emptyCategories}>
          Aucune catégorie ne correspond à cette recherche.
        </Text>
      )}

      <View style={styles.nearbyCard}>
        <Text style={styles.sectionTitle}>Autour de vous</Text>
        {providersQuery.isLoading ? (
          <Text style={styles.nearbyCopy}>Recherche des prestataires…</Text>
        ) : providersQuery.isError ? (
          <Text accessibilityRole="alert" style={styles.errorCopy}>
            {providersQuery.error.message}
          </Text>
        ) : providersQuery.data?.length ? (
          providersQuery.data.map((provider) => (
            <Pressable
              key={provider.id}
              accessibilityRole="button"
              accessibilityLabel={`Voir la fiche de ${provider.display_name}`}
              onPress={() => router.push(`/providers/${provider.id}`)}
              style={({ pressed }) => [
                styles.providerRow,
                pressed && styles.pressed,
              ]}
            >
              <View style={styles.avatar}>
                <Text style={styles.avatarText}>
                  {provider.display_name.charAt(0).toLocaleUpperCase("fr")}
                </Text>
              </View>
              <View style={styles.providerInfo}>
                <Text style={styles.providerName}>{provider.display_name}</Text>
                <Text style={styles.providerCategory}>
                  {provider.categories
                    .map((category) => category.name)
                    .join(" · ")}
                </Text>
                <View style={styles.providerMeta}>
                  <MapPin color={tokens.color.text.secondary} size={12} />
                  <Text style={styles.providerArea}>
                    {provider.public_area}
                  </Text>
                </View>
                <View style={styles.providerMeta}>
                  <Star
                    color={
                      provider.rating_average === null
                        ? tokens.color.text.secondary
                        : tokens.color.brand.yellow
                    }
                    fill={
                      provider.rating_average === null
                        ? "none"
                        : tokens.color.brand.yellow
                    }
                    size={12}
                  />
                  <Text style={styles.providerRating}>
                    {provider.rating_average === null
                      ? "Pas encore d’avis"
                      : `${provider.rating_average.toLocaleString("fr-FR")}/5 · ${provider.rating_count} avis`}
                  </Text>
                </View>
              </View>
            </Pressable>
          ))
        ) : (
          <Text style={styles.nearbyCopy}>
            Aucun prestataire vérifié dans cette catégorie pour le moment.
          </Text>
        )}
      </View>

      <ButtonLink
        href="/requests/new"
        label="Publier une demande"
        variant="primary"
      />

      <View style={styles.navigation}>
        <ButtonLink
          href="/requests"
          label="Mes demandes"
          style={styles.navItem}
        />
        <ButtonLink
          href="/orders"
          label="Mes commandes"
          style={styles.navItem}
        />
        <ButtonLink
          href="/conversations"
          label="Messages"
          style={styles.navItem}
        />
        <ButtonLink href="/profile" label="Mon profil" style={styles.navItem} />
      </View>

      <Text style={styles.trustNote}>
        Des services proches, des échanges en toute confiance.
      </Text>

      <ButtonLink href="/auth" label="Se connecter" />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: {
    flexGrow: 1,
    padding: tokens.spacing[6],
    paddingTop: tokens.spacing[8],
    gap: tokens.spacing[4],
    backgroundColor: tokens.color.surface.canvas,
  },
  top: {
    // Bandeau pleine largeur, annulant la marge du conteneur pour toucher les bords.
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: tokens.spacing[2],
    backgroundColor: tokens.color.brand.navy,
    marginHorizontal: -tokens.spacing[6],
    marginTop: -tokens.spacing[8],
    paddingHorizontal: tokens.spacing[6],
    paddingBottom: tokens.spacing[4],
  },
  brand: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "800",
  },
  locationPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: tokens.spacing[1],
    backgroundColor: "rgba(255, 255, 255, 0.14)",
    borderRadius: tokens.radius.pill,
    paddingHorizontal: tokens.spacing[3],
    paddingVertical: tokens.spacing[1],
  },
  location: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  hero: {
    height: 230,
    borderRadius: tokens.radius.large,
    overflow: "hidden",
    marginTop: tokens.spacing[2],
    backgroundColor: tokens.color.brand.navy,
  },
  heroImage: {
    ...StyleSheet.absoluteFill,
    width: "100%",
    height: "100%",
  },
  // Superposition bleu marine seulement sous le texte, pour garder les visages visibles.
  heroText: {
    position: "absolute",
    left: 0,
    right: 0,
    bottom: 0,
    gap: tokens.spacing[1],
    padding: tokens.spacing[4],
    paddingTop: tokens.spacing[6],
    backgroundColor: "rgba(11, 45, 91, 0.72)",
  },
  greeting: {
    color: "#E2E8F0",
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  title: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.title,
    fontWeight: "800",
    lineHeight: tokens.typography.lineHeight.title,
  },
  searchBox: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.medium,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    backgroundColor: tokens.color.surface.primary,
    flexDirection: "row",
    alignItems: "center",
    gap: tokens.spacing[2],
    paddingHorizontal: tokens.spacing[4],
  },
  searchInput: {
    flex: 1,
    minHeight: tokens.touchTarget.minimum,
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  sectionHeading: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "baseline",
    marginTop: tokens.spacing[2],
  },
  sectionTitle: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "700",
  },
  sectionHint: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  categoryGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "space-between",
    gap: tokens.spacing[3],
  },
  categoryCard: {
    // Fond blanc plein et ombre pour que les boutons se détachent du fond.
    width: "48%",
    shadowColor: "#0B2D5B",
    shadowOpacity: 0.08,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 2 },
    elevation: 2,
    minHeight: tokens.layout.categoryCardMinHeight,
    alignItems: "center",
    justifyContent: "center",
    gap: tokens.spacing[2],
    borderRadius: tokens.radius.medium,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    backgroundColor: tokens.color.surface.primary,
    padding: tokens.spacing[2],
  },
  categoryCardActive: {
    borderColor: tokens.color.brand.navy,
    borderWidth: 2,
  },
  iconCircle: {
    width: tokens.touchTarget.minimum,
    height: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.pill,
    backgroundColor: "rgba(11, 45, 91, 0.08)",
    alignItems: "center",
    justifyContent: "center",
  },
  iconCircleActive: {
    backgroundColor: tokens.color.brand.navy,
  },
  categoryText: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
    fontWeight: "600",
    textAlign: "center",
  },
  categoryTextActive: {
    color: tokens.color.brand.navy,
    fontWeight: "700",
  },
  emptyCategories: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    paddingVertical: tokens.spacing[4],
  },
  nearbyCard: {
    borderRadius: tokens.radius.large,
    backgroundColor: tokens.color.surface.primary,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    padding: tokens.spacing[4],
    gap: tokens.spacing[3],
  },
  nearbyCopy: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    lineHeight: tokens.typography.lineHeight.body,
  },
  errorCopy: {
    color: tokens.color.status.error,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    lineHeight: tokens.typography.lineHeight.body,
  },
  providerRow: {
    flexDirection: "row",
    gap: tokens.spacing[3],
    borderTopWidth: 1,
    borderTopColor: tokens.color.border.default,
    paddingTop: tokens.spacing[3],
  },
  avatar: {
    width: tokens.touchTarget.minimum,
    height: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.pill,
    backgroundColor: tokens.color.brand.navy,
    alignItems: "center",
    justifyContent: "center",
  },
  avatarText: {
    color: tokens.color.text.inverse,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "700",
  },
  providerInfo: {
    flex: 1,
    gap: tokens.spacing[1],
  },
  providerName: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  providerCategory: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
    fontWeight: "600",
  },
  providerMeta: {
    flexDirection: "row",
    alignItems: "center",
    gap: tokens.spacing[1],
  },
  providerArea: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  providerRating: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  navigation: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: tokens.spacing[2],
  },
  navItem: {
    flexBasis: "48%",
    flexGrow: 1,
  },
  trustNote: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
    textAlign: "center",
    marginTop: tokens.spacing[2],
  },
  pressed: {
    opacity: 0.75,
  },
});
