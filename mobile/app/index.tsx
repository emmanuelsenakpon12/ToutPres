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
import { useMemo, useState } from "react";
import {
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
      <View style={styles.top}>
        <Text style={styles.brand}>ToutPrès</Text>
        <View style={styles.locationPill}>
          <MapPin color={tokens.color.text.secondary} size={14} />
          <Text style={styles.location}>Bénin · Zone à préciser</Text>
        </View>
      </View>

      <View style={styles.hero}>
        <Text style={styles.greeting}>Bonjour, bienvenue</Text>
        <Text style={styles.title}>De quel service avez-vous besoin ?</Text>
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
            <View key={provider.id} style={styles.providerRow}>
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
            </View>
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
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: tokens.spacing[2],
  },
  brand: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "800",
  },
  locationPill: {
    flexDirection: "row",
    alignItems: "center",
    gap: tokens.spacing[1],
    backgroundColor: tokens.color.surface.primary,
    borderRadius: tokens.radius.pill,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    paddingHorizontal: tokens.spacing[3],
    paddingVertical: tokens.spacing[1],
  },
  location: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  hero: {
    gap: tokens.spacing[1],
    marginTop: tokens.spacing[2],
  },
  greeting: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
  },
  title: {
    color: tokens.color.text.primary,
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
    width: "48%",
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
    backgroundColor: tokens.color.surface.canvas,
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
