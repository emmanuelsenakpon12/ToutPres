import { useRouter, type Href } from "expo-router";
import type { ReactNode } from "react";
import {
  Pressable,
  StyleSheet,
  Text,
  type StyleProp,
  type ViewStyle,
} from "react-native";

import { tokens } from "../theme/tokens";

type Variant = "primary" | "secondary";

type ButtonProps = {
  label: string;
  onPress: () => void;
  variant?: Variant;
  disabled?: boolean;
  icon?: ReactNode;
  style?: StyleProp<ViewStyle>;
  accessibilityLabel?: string;
};

/**
 * Bouton tactile réutilisable. Gère l'appui (onPress) et l'état désactivé,
 * avec une cible d'au moins 44 px.
 */
export function Button({
  label,
  onPress,
  variant = "primary",
  disabled = false,
  icon,
  style,
  accessibilityLabel,
}: ButtonProps) {
  const isPrimary = variant === "primary";
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityState={{ disabled, busy: disabled }}
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.base,
        isPrimary ? styles.primary : styles.secondary,
        pressed && styles.pressed,
        disabled && styles.disabled,
        style,
      ]}
    >
      {icon}
      <Text
        style={[
          styles.label,
          isPrimary ? styles.labelPrimary : styles.labelSecondary,
        ]}
      >
        {label}
      </Text>
    </Pressable>
  );
}

/** Bouton qui navigue vers une route Expo Router au lieu d'utiliser Link asChild. */
export function ButtonLink({
  href,
  label,
  variant = "secondary",
  icon,
  style,
}: {
  href: string;
  label: string;
  variant?: Variant;
  icon?: ReactNode;
  style?: StyleProp<ViewStyle>;
}) {
  const router = useRouter();
  return (
    <Button
      label={label}
      variant={variant}
      icon={icon}
      style={style}
      onPress={() => router.push(href as Href)}
    />
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: tokens.touchTarget.minimum,
    borderRadius: tokens.radius.medium,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: tokens.spacing[2],
    paddingHorizontal: tokens.spacing[4],
    paddingVertical: tokens.spacing[2],
  },
  primary: {
    backgroundColor: tokens.color.brand.navy,
    borderWidth: 1,
    borderColor: tokens.color.brand.navy,
  },
  secondary: {
    backgroundColor: tokens.color.surface.primary,
    borderWidth: 1,
    borderColor: tokens.color.brand.navy,
  },
  label: {
    fontFamily: tokens.typography.family,
    fontSize: tokens.typography.size.body,
    fontWeight: "700",
    textAlign: "center",
  },
  labelPrimary: {
    color: tokens.color.text.inverse,
  },
  labelSecondary: {
    color: tokens.color.brand.navy,
  },
  pressed: {
    opacity: 0.75,
  },
  disabled: {
    opacity: 0.5,
  },
});
