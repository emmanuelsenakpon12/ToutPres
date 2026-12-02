export const START_CODE_LENGTH = 4;

/** Ne garde que les chiffres, au plus START_CODE_LENGTH. */
export function normalizeStartCodeInput(raw: string): string {
  return raw.replace(/\D/g, "").slice(0, START_CODE_LENGTH);
}

export function isValidStartCode(code: string): boolean {
  return new RegExp(`^\\d{${START_CODE_LENGTH}}$`).test(code);
}

/** Espace entre chiffres pour une lecture à voix haute sans ambiguïté (ex. « 4 2 1 7 »). */
export function formatStartCodeForDisplay(code: string): string {
  return code.split("").join(" ");
}
