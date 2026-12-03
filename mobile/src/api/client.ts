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
  rating_average: z.number().nullable(),
  rating_count: z.number().int(),
});

const requestResponseSchema = z.object({
  id: z.string().uuid(),
  title: z.string(),
  status: z.string(),
});

const serviceRequestSchema = z.object({
  id: z.string().uuid(),
  category: z.number(),
  title: z.string(),
  description: z.string(),
  public_area: z.string(),
  status: z.string(),
  created_at: z.string(),
});

const proposalSchema = z.object({
  id: z.number(),
  message: z.string(),
  price_xof: z.number().int(),
  status: z.string(),
  provider_name: z.string(),
  created_at: z.string(),
});

const orderSchema = z.object({
  id: z.string().uuid(),
  request_id: z.string().uuid(),
  request_title: z.string(),
  amount_xof: z.number().int(),
  commission_xof: z.number().int(),
  status: z.string(),
  held_balance_xof: z.number().int(),
  created_at: z.string(),
  updated_at: z.string(),
});

const conversationSchema = z.object({
  id: z.number(),
  request_id: z.string().uuid(),
  request_title: z.string(),
  public_area: z.string(),
  counterpart_name: z.string(),
  created_at: z.string(),
});

const messageSchema = z.object({
  id: z.number(),
  body: z.string(),
  kind: z.enum(["text", "payment_link", "system"]),
  metadata: z.record(z.string(), z.unknown()),
  sender_name: z.string(),
  created_at: z.string(),
});

const providerProfileSchema = z.object({
  display_name: z.string(),
  description: z.string(),
  public_area: z.string(),
  categories: z.array(z.number()),
  verification_status: z.enum(["pending", "verified", "suspended"]),
});

const reviewSchema = z.object({
  id: z.number(),
  rating: z.number().int(),
  comment: z.string(),
  author_name: z.string(),
  is_mine: z.boolean(),
  created_at: z.string(),
});

const providerDetailSchema = z.object({
  id: z.number(),
  display_name: z.string(),
  description: z.string(),
  public_area: z.string(),
  categories: z.array(categorySchema),
  rating_average: z.number().nullable(),
  rating_count: z.number().int(),
  completed_jobs_count: z.number().int(),
  realisations: z.array(
    z.object({ category: z.string(), completed_at: z.string() }),
  ),
  reviews: z.array(reviewSchema),
});

export type ProviderDetail = z.infer<typeof providerDetailSchema>;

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
export type ServiceRequest = z.infer<typeof serviceRequestSchema>;
export type Proposal = z.infer<typeof proposalSchema>;
export type Order = z.infer<typeof orderSchema>;
export type Conversation = z.infer<typeof conversationSchema>;
export type Message = z.infer<typeof messageSchema>;
export type ProviderProfile = z.infer<typeof providerProfileSchema>;
export type Review = z.infer<typeof reviewSchema>;

/**
 * Extrait un message métier lisible d'une réponse d'erreur de l'API.
 * Gère `{ "detail": "..." }` et les erreurs de validation `{ "champ": ["..."] }`.
 */
export function readBusinessMessage(body: unknown): string | null {
  if (typeof body !== "object" || body === null) {
    return null;
  }
  if ("detail" in body && typeof body.detail === "string") {
    return body.detail;
  }
  for (const value of Object.values(body)) {
    if (typeof value === "string") {
      return value;
    }
    if (Array.isArray(value) && typeof value[0] === "string") {
      return value[0];
    }
  }
  return null;
}

// Statuts dont le message renvoyé par l'API est en français et sans donnée sensible.
const BUSINESS_ERROR_STATUSES = [400, 409, 422, 423];

async function requestJson<T>(
  path: string,
  schema: z.ZodType<T>,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, init);
  if (!response.ok) {
    if (BUSINESS_ERROR_STATUSES.includes(response.status)) {
      const message = await response
        .json()
        .then(readBusinessMessage)
        .catch(() => null);
      if (message) {
        throw new Error(message);
      }
    }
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
      response.status === 429
        ? "Trop de demandes de code. Réessayez plus tard."
        : "Impossible d’envoyer le code. Vérifiez le numéro et réessayez.",
    );
  }
  return z.object({ detail: z.string() }).parse(await response.json());
}

export function verifyCode(
  phoneNumber: string,
  code: string,
  role: "client" | "provider",
) {
  return requestJson("/auth/verify/", verifiedSessionSchema, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ phone_number: phoneNumber, role, code }),
  });
}

export function fetchCategories() {
  return requestJson("/categories/", z.array(categorySchema));
}

export function fetchProviders(category?: string) {
  const query = category ? `?category=${encodeURIComponent(category)}` : "";
  return requestJson(`/providers/${query}`, z.array(providerSchema));
}

export function fetchProviderDetail(id: number) {
  return requestJson(`/providers/${id}/`, providerDetailSchema);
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

export function fetchServiceRequests(accessToken: string) {
  return requestJson("/requests/", z.array(serviceRequestSchema), {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export function fetchProposals(requestId: string, accessToken: string) {
  return requestJson(
    `/requests/${encodeURIComponent(requestId)}/proposals/`,
    z.array(proposalSchema),
    { headers: { Authorization: `Bearer ${accessToken}` } },
  );
}

export function sendProposal(
  requestId: string,
  input: { message: string; price_xof: number },
  accessToken: string,
) {
  return requestJson(
    `/requests/${encodeURIComponent(requestId)}/proposals/`,
    proposalSchema,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(input),
    },
  );
}

export function acceptProposal(proposalId: number, accessToken: string) {
  return requestJson(
    `/proposals/${proposalId}/accept/`,
    z.object({ proposal: proposalSchema, order: orderSchema }),
    {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    },
  );
}

export function fetchOrders(accessToken: string) {
  return requestJson("/orders/", z.array(orderSchema), {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export function startPayment(orderId: string, accessToken: string) {
  return requestJson(
    `/orders/${encodeURIComponent(orderId)}/payment-attempts/`,
    z.object({
      id: z.string().uuid(),
      status: z.string(),
      amount_xof: z.number().int(),
      expires_at: z.string(),
      checkout_url: z.string(),
    }),
    {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    },
  );
}

export function simulatePaymentSuccess(attemptId: string, accessToken: string) {
  return requestJson(
    `/payment-attempts/${encodeURIComponent(attemptId)}/simulate-success/`,
    z.object({ status: z.string() }),
    {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    },
  );
}

/** Le client génère son code de démarrage ; affiché une seule fois. */
export function issueStartCode(orderId: string, accessToken: string) {
  return requestJson(
    `/orders/${encodeURIComponent(orderId)}/start-code/`,
    z.object({ start_code: z.string().regex(/^\d{4}$/) }),
    {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    },
  );
}

/** Le prestataire saisit le code communiqué par le client. */
export function startOrder(orderId: string, code: string, accessToken: string) {
  return requestJson(
    `/orders/${encodeURIComponent(orderId)}/start/`,
    orderSchema,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ code }),
    },
  );
}

export function confirmOrder(orderId: string, accessToken: string) {
  return requestJson(
    `/orders/${encodeURIComponent(orderId)}/confirm/`,
    z.object({ order: orderSchema, released: z.boolean() }),
    {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    },
  );
}

export function cancelOrder(orderId: string, accessToken: string) {
  return requestJson(
    `/orders/${encodeURIComponent(orderId)}/cancel/`,
    orderSchema,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${accessToken}` },
    },
  );
}

export function openOrderDispute(
  orderId: string,
  reason: string,
  accessToken: string,
) {
  return requestJson(
    `/orders/${encodeURIComponent(orderId)}/disputes/`,
    z.object({ id: z.number(), status: z.string() }),
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ reason }),
    },
  );
}

export function fetchConversations(accessToken: string) {
  return requestJson("/conversations/", z.array(conversationSchema), {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export function fetchMessages(conversationId: number, accessToken: string) {
  return requestJson(
    `/conversations/${conversationId}/messages/`,
    z.array(messageSchema),
    { headers: { Authorization: `Bearer ${accessToken}` } },
  );
}

export function sendMessage(
  conversationId: number,
  body: string,
  accessToken: string,
) {
  return requestJson(
    `/conversations/${conversationId}/messages/`,
    messageSchema,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ body }),
    },
  );
}

export function fetchProviderProfile(accessToken: string) {
  return requestJson("/provider-profile/", providerProfileSchema, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export function updateProviderProfile(
  input: Pick<ProviderProfile, "display_name" | "description" | "public_area">,
  accessToken: string,
) {
  return requestJson("/provider-profile/", providerProfileSchema, {
    method: "PATCH",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(input),
  });
}

export function exportOwnData(accessToken: string) {
  return requestJson("/profile/export/", z.record(z.string(), z.unknown()), {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export function requestAccountDeletion(accessToken: string) {
  return requestJson("/profile/deletion/", z.object({ detail: z.string() }), {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ confirm: true }),
  });
}

export function createReview(
  orderId: string,
  input: { rating: number; comment: string },
  accessToken: string,
) {
  return requestJson(
    `/orders/${encodeURIComponent(orderId)}/reviews/`,
    reviewSchema,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(input),
    },
  );
}

export function fetchReviews(orderId: string, accessToken: string) {
  return requestJson(
    `/orders/${encodeURIComponent(orderId)}/reviews/`,
    z.array(reviewSchema),
    { headers: { Authorization: `Bearer ${accessToken}` } },
  );
}
