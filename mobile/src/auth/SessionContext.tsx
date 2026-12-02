import * as SecureStore from "expo-secure-store";
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { verifiedSessionSchema, type VerifiedSession } from "../api/client";

const SESSION_KEY = "toutpres.session.v1";

type SessionState = {
  session: VerifiedSession | null;
  isLoading: boolean;
  storageError: string | null;
  saveSession: (value: VerifiedSession) => Promise<void>;
  clearSession: () => Promise<void>;
};

const SessionContext = createContext<SessionState | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<VerifiedSession | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [storageError, setStorageError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    SecureStore.getItemAsync(SESSION_KEY)
      .then((stored) => {
        if (!stored || !active) {
          return;
        }
        const parsed = verifiedSessionSchema.safeParse(JSON.parse(stored));
        if (!parsed.success) {
          throw new Error("Session enregistrée invalide.");
        }
        setSession(parsed.data);
      })
      .catch(() => {
        if (active) {
          setStorageError(
            "Impossible de lire la session sécurisée sur cet appareil.",
          );
        }
      })
      .finally(() => {
        if (active) {
          setIsLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  const value = useMemo<SessionState>(
    () => ({
      session,
      isLoading,
      storageError,
      async saveSession(nextSession) {
        await SecureStore.setItemAsync(
          SESSION_KEY,
          JSON.stringify(nextSession),
        );
        setSession(nextSession);
        setStorageError(null);
      },
      async clearSession() {
        await SecureStore.deleteItemAsync(SESSION_KEY);
        setSession(null);
        setStorageError(null);
      },
    }),
    [isLoading, session, storageError],
  );

  return (
    <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
  );
}

export function useSession() {
  const context = useContext(SessionContext);
  if (!context) {
    throw new Error("useSession doit être utilisé dans SessionProvider.");
  }
  return context;
}
