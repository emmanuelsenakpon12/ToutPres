import {
  Accessibility,
  BookOpen,
  Hammer,
  Leaf,
  Search,
  Truck,
  Wrench,
  Zap,
} from "lucide-react-native";
import { Link } from "expo-router";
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

import { tokens } from "../src/theme/tokens";
import { fetchProviders } from "../src/api/client";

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
        <Text style={styles.location}>Bénin · Zone à préciser</Text>
      </View>

      <Text style={styles.greeting}>Bonjour, bienvenue</Text>
      <Text style={styles.title}>De quel service avez-vous besoin ?</Text>

      <View style={styles.searchBox}>
        <Search
          color={tokens.color.text.secondary}
          size={tokens.icon.medium}
          accessible={false}
        />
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
        {filteredCategories.map(({ name, slug, Icon }) => (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={`Rechercher : ${name}`}
            onPress={() => {
              setSearch(name);
              setSelectedCategory(slug);
            }}
            key={name}
            style={({ pressed }) => [
              styles.categoryCard,
              pressed && styles.pressed,
            ]}
          >
            <View style={styles.iconCircle}>
              <Icon
                color={tokens.color.brand.navy}
                size={tokens.icon.medium}
                accessible={false}
              />
            </View>
            <Text style={styles.categoryText}>{name}</Text>
          </Pressable>
        ))}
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
          <Text accessibilityRole="alert" style={styles.nearbyCopy}>
            {providersQuery.error.message}
          </Text>
        ) : providersQuery.data?.length ? (
          providersQuery.data.map((provider) => (
            <View key={provider.id} style={styles.providerCard}>
              <Text style={styles.providerName}>{provider.display_name}</Text>
              <Text style={styles.nearbyCopy}>
                {provider.categories
                  .map((category) => category.name)
                  .join(" · ")}
              </Text>
              <Text style={styles.providerArea}>{provider.public_area}</Text>
              <Text style={styles.providerRating}>
                {provider.rating_average === null
                  ? "Pas encore d’avis"
                  : `${provider.rating_average.toLocaleString("fr-FR")}/5 · ${provider.rating_count} avis`}
              </Text>
            </View>
          ))
        ) : (
          <Text style={styles.nearbyCopy}>
            Aucun prestataire vérifié dans cette catégorie pour le moment.
          </Text>
        )}
      </View>

      <Link href="/requests/new" asChild>
        <Pressable
          accessibilityRole="button"
          style={({ pressed }) => [
            styles.primaryButton,
            pressed && styles.pressed,
          ]}
        >
          <Text style={styles.primaryButtonText}>Publier une demande</Text>
        </Pressable>
      </Link>

      <View style={styles.navigation}>
        <Link href="/requests" asChild>
          <Pressable
            accessibilityRole="button"
            style={({ pressed }) => [
              styles.secondaryButton,
              pressed && styles.pressed,
            ]}
          >
            <Text style={styles.secondaryButtonText}>Mes demandes</Text>
          </Pressable>
        </Link>
        <Link href="/orders" asChild>
          <Pressable
            accessibilityRole="button"
            style={({ pressed }) => [
              styles.secondaryButton,
              pressed && styles.pressed,
            ]}
          >
            <Text style={styles.secondaryButtonText}>Mes commandes</Text>
          </Pressable>
        </Link>
        <Link href="/conversations" asChild>
          <Pressable
            accessibilityRole="button"
            style={({ pressed }) => [
              styles.secondaryButton,
              pressed && styles.pressed,
            ]}
          >
            <Text style={styles.secondaryButtonText}>Messages</Text>
          </Pressable>
        </Link>
        <Link href="/profile" asChild>
          <Pressable
            accessibilityRole="button"
            style={({ pressed }) => [
              styles.secondaryButton,
              pressed && styles.pressed,
            ]}
          >
            <Text style={styles.secondaryButtonText}>
              Mon profil et mes données
            </Text>
          </Pressable>
        </Link>
      </View>

      <Text style={styles.trustNote}>
        Des services proches, des échanges en toute confiance.
      </Text>

      <Link href="/auth" asChild>
        <Pressable
          accessibilityRole="button"
          style={({ pressed }) => [
            styles.secondaryButton,
            pressed && styles.pressed,
          ]}
        >
          <Text style={styles.secondaryButtonText}>Se connecter</Text>
        </Pressable>
      </Link>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: {
    flexGrow: 1,
    padding: tokens.spacing[6],
    paddingTop: tokens.spacing[8],
    gap: tokens.spacing[4],
  },
  providerCard: {
    borderTopWidth: 1,
    borderTopColor: tokens.color.border.default,
    paddingTop: tokens.spacing[3],
    gap: tokens.spacing[1],
  },
  providerName: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  providerArea: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  providerRating: {
    color: tokens.color.status.info,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  top: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  brand: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.heading,
    fontWeight: "700",
  },
  location: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
  },
  greeting: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    marginTop: tokens.spacing[4],
  },
  title: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.title,
    fontWeight: "700",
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
    gap: tokens.spacing[3],
  },
  categoryCard: {
    width: tokens.layout.categoryCardBasis,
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
  iconCircle: {
    width: tokens.touchTarget.minimum,
    height: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.pill,
    backgroundColor: tokens.color.surface.canvas,
    alignItems: "center",
    justifyContent: "center",
  },
  categoryText: {
    color: tokens.color.text.primary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.small,
    fontWeight: "600",
    textAlign: "center",
  },
  emptyCategories: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    paddingVertical: tokens.spacing[4],
  },
  nearbyCard: {
    borderRadius: tokens.radius.medium,
    backgroundColor: tokens.color.surface.primary,
    borderWidth: 1,
    borderColor: tokens.color.border.default,
    padding: tokens.spacing[4],
    gap: tokens.spacing[2],
  },
  nearbyCopy: {
    color: tokens.color.text.secondary,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    lineHeight: tokens.typography.lineHeight.body,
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
  secondaryButton: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.medium,
    borderWidth: 1,
    borderColor: tokens.color.brand.navy,
    alignItems: "center",
    justifyContent: "center",
  },
  secondaryButtonText: {
    color: tokens.color.brand.navy,
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
  },
  navigation: {
    gap: tokens.spacing[2],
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
