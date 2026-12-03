import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";

/**
 * Stockage de la session selon la plateforme.
 * - Téléphone : coffre sécurisé du système (expo-secure-store).
 * - Web : sessionStorage, effacé à la fermeture de l'onglet ; expo-secure-store n'existe pas sur le web.
 */
export async function getStoredItem(key: string): Promise<string | null> {
  if (Platform.OS === "web") {
    return globalThis.sessionStorage?.getItem(key) ?? null;
  }
  return SecureStore.getItemAsync(key);
}

export async function setStoredItem(key: string, value: string): Promise<void> {
  if (Platform.OS === "web") {
    globalThis.sessionStorage?.setItem(key, value);
    return;
  }
  await SecureStore.setItemAsync(key, value);
}

export async function deleteStoredItem(key: string): Promise<void> {
  if (Platform.OS === "web") {
    globalThis.sessionStorage?.removeItem(key);
    return;
  }
  await SecureStore.deleteItemAsync(key);
}
