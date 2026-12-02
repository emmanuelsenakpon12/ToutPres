import { z } from "zod";

const apiBaseUrl =
  process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:8000/api";

const categorySchema = z.object({
  id: z.number(),
  name: z.string(),
  slug: z.string(),
});

const providerSchema = z.object({
  id: z.number(),
  display_name: z.string(),
  description: z.string(),
  public_area: z.string(),
  categories: z.array(categorySchema),
  distance_km: z.number().nullable(),
});

const requestResponseSchema = z.object({
  id: z.string().uuid(),
  title: z.string(),
  status: z.string(),
});

export const verifiedSessionSchema = z.object({
  tokens: z.object({ access: z.string(), refresh: z.string() }),
  user: z.object({
    id: z.number(),
    phone_number: z.string(),
    role: z.enum(["client", "provider"]),
    is_phone_verified: z.boolean(),
  }),
});

export type Category = z.infer<typeof categorySchema>;
export type Provider = z.infer<typeof providerSchema>;
export type VerifiedSession = z.infer<typeof verifiedSessionSchema>;

async function requestJson<T>(
  path: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, init);
  if (!response.ok) {
    throw new Error(
      response.status === 401
        ? "Votre session a expiré. Reconnectez-vous."
        : "Le service est momentanément indisponible. Réessayez.",
    );
  }
  return schema.parse(await response.json());
}

export async function requestVerificationCode(
  phoneNumber: string,
  role: "client" | "provider",
) {
  const response = await fetch(`${apiBaseUrl}/auth/register/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone_number: phoneNumber, role }),
  });
  if (!response.ok) {
    throw new Error(
      "Impossible d’envoyer le code. Vérifiez le numéro et réessayez.",
    );
  }
  return z.object({ detail: z.string() }).parse(await response.json());
}

export function verifyCode(phoneNumber: string, code: string) {
  return requestJson("/auth/verify/", verifiedSessionSchema, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone_number: phoneNumber, code }),
  });
}

export function fetchCategories() {
  return requestJson("/categories/", z.array(categorySchema));
}

export function fetchProviders(category?: string) {
  const query = category ? `?category=${encodeURIComponent(category)}` : "";
  return requestJson(`/providers/${query}`, z.array(providerSchema));
}

export type CreateRequestInput = {
  category: number;
  title: string;
  description: string;
  publicArea: string;
};

export function createServiceRequest(
  input: CreateRequestInput,
  accessToken: string,
) {
  return requestJson("/requests/", requestResponseSchema, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      category: input.category,
      title: input.title,
      description: input.description,
      public_area: input.publicArea,
    }),
  });
}
