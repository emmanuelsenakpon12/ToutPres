import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";

import { verifiedSessionSchema, type VerifiedSession } from "../api/client";
import {
  deleteStoredItem,
  getStoredItem,
  setStoredItem,
} from "./sessionStorage";

// Une session par rôle : un même numéro peut avoir un compte client et un compte prestataire.
const STORAGE_KEY = "toutpres.sessions.v2";
const LEGACY_KEY = "toutpres.session.v1";

type Role = VerifiedSession["user"]["role"];
type SessionMap = Partial<Record<Role, VerifiedSession>>;

type StoredState = {
  activeRole: Role | null;
  sessions: SessionMap;
};

type SessionState = {
  /** Compte actif (client ou prestataire), ou null. */
  session: VerifiedSession | null;
  /** Sessions déjà ouvertes sur cet appareil, par rôle. */
  sessions: SessionMap;
  isLoading: boolean;
  storageError: string | null;
  saveSession: (value: VerifiedSession) => Promise<void>;
  /** Passe sur le compte de l'autre rôle, s'il est déjà connecté sur cet appareil. */
  switchRole: (role: Role) => Promise<boolean>;
  /** Déconnecte tous les comptes de cet appareil. */
  clearSession: () => Promise<void>;
};

const SessionContext = createContext<SessionState | null>(null);

function parseState(raw: string): StoredState | null {
  const data: unknown = JSON.parse(raw);
  if (typeof data !== "object" || data === null || !("sessions" in data)) {
    return null;
  }
  const sessions: SessionMap = {};
  const entries = Object.entries(
    (data as { sessions: Record<string, unknown> }).sessions,
  );
  for (const [role, value] of entries) {
    const parsed = verifiedSessionSchema.safeParse(value);
    if (parsed.success && parsed.data.user.role === role) {
      sessions[parsed.data.user.role] = parsed.data;
    }
  }
  const active = (data as { activeRole?: unknown }).activeRole;
  const activeRole =
    active === "client" || active === "provider" ? active : null;
  return { activeRole, sessions };
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<StoredState>({
    activeRole: null,
    sessions: {},
  });
  const [isLoading, setIsLoading] = useState(true);
  const [storageError, setStorageError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      const stored = await getStoredItem(STORAGE_KEY);
      if (stored) {
        return parseState(stored);
      }
      // Migration : ancienne session à un seul compte.
      const legacy = await getStoredItem(LEGACY_KEY);
      if (!legacy) {
        return null;
      }
      const parsed = verifiedSessionSchema.safeParse(JSON.parse(legacy));
      if (!parsed.success) {
        throw new Error("Session enregistrée invalide.");
      }
      return {
        activeRole: parsed.data.user.role,
        sessions: { [parsed.data.user.role]: parsed.data },
      };
    })()
      .then((loaded) => {
        if (loaded && active) {
          setState(loaded);
        }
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

  const value = useMemo<SessionState>(() => {
    async function persist(next: StoredState) {
      await setStoredItem(STORAGE_KEY, JSON.stringify(next));
      setState(next);
      setStorageError(null);
    }

    return {
      session: state.activeRole
        ? (state.sessions[state.activeRole] ?? null)
        : null,
      sessions: state.sessions,
      isLoading,
      storageError,
      async saveSession(nextSession) {
        const role = nextSession.user.role;
        await persist({
          activeRole: role,
          sessions: { ...state.sessions, [role]: nextSession },
        });
        await deleteStoredItem(LEGACY_KEY);
      },
      async switchRole(role) {
        if (!state.sessions[role]) {
          return false;
        }
        await persist({ ...state, activeRole: role });
        return true;
      },
      async clearSession() {
        await deleteStoredItem(STORAGE_KEY);
        await deleteStoredItem(LEGACY_KEY);
        setState({ activeRole: null, sessions: {} });
        setStorageError(null);
      },
    };
  }, [isLoading, state, storageError]);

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
