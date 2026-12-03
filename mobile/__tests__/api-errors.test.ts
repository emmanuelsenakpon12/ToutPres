import { describe, expect, it, jest } from "@jest/globals";

import {
  readBusinessMessage,
  requestVerificationCode,
  verifyCode,
} from "../src/api/client";

describe("readBusinessMessage", () => {
  it("lit le champ detail", () => {
    expect(readBusinessMessage({ detail: "Numéro déjà utilisé." })).toBe(
      "Numéro déjà utilisé.",
    );
  });

  it("lit une erreur de validation par champ", () => {
    expect(readBusinessMessage({ code: ["Code invalide ou expiré."] })).toBe(
      "Code invalide ou expiré.",
    );
  });

  it("renvoie null pour un corps inattendu", () => {
    expect(readBusinessMessage(null)).toBeNull();
    expect(readBusinessMessage({ autre: 42 })).toBeNull();
  });
});

describe("verifyCode", () => {
  it("affiche le message métier d'un code incorrect (400)", async () => {
    global.fetch = jest.fn(
      async () =>
        new Response(JSON.stringify({ code: ["Code invalide ou expiré."] }), {
          status: 400,
          headers: { "Content-Type": "application/json" },
        }),
    ) as unknown as typeof fetch;

    await expect(
      verifyCode("+22997123456", "000000", "client"),
    ).rejects.toThrow("Code invalide ou expiré.");
  });

  it("garde le message générique pour une erreur serveur (500)", async () => {
    global.fetch = jest.fn(
      async () => new Response("oops", { status: 500 }),
    ) as unknown as typeof fetch;

    await expect(
      verifyCode("+22997123456", "000000", "client"),
    ).rejects.toThrow("Le service est momentanément indisponible. Réessayez.");
  });
});

describe("requestVerificationCode", () => {
  it("explique le blocage en cas de trop de demandes (429)", async () => {
    global.fetch = jest.fn(
      async () =>
        new Response(JSON.stringify({ detail: "Request was throttled." }), {
          status: 429,
        }),
    ) as unknown as typeof fetch;

    await expect(
      requestVerificationCode("+22997123456", "client"),
    ).rejects.toThrow("Trop de demandes de code. Réessayez plus tard.");
  });
});
