import {
  formatStartCodeForDisplay,
  isValidStartCode,
  normalizeStartCodeInput,
} from "../src/orders/startCode";

describe("code de démarrage", () => {
  it("ne retient que les chiffres, sur 4 caractères au plus", () => {
    expect(normalizeStartCodeInput("4a2-1 7 9")).toBe("4217");
    expect(normalizeStartCodeInput("")).toBe("");
  });

  it("n'accepte que exactement 4 chiffres", () => {
    expect(isValidStartCode("4217")).toBe(true);
    expect(isValidStartCode("421")).toBe(false);
    expect(isValidStartCode("42170")).toBe(false);
    expect(isValidStartCode("42a7")).toBe(false);
  });

  it("affiche le code chiffre par chiffre pour une lecture sans ambiguïté", () => {
    expect(formatStartCodeForDisplay("4217")).toBe("4 2 1 7");
  });
});
