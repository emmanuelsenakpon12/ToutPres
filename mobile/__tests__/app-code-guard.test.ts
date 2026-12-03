import { readdirSync, readFileSync, statSync } from "fs";
import { join, relative } from "path";

// Garde-fou : le code applicatif ne doit jamais importer de code de test.
// Expo Router traite chaque fichier de app/ comme une route : un fichier de test
// placé là est bundlé dans l'application et échoue avec "expect is not defined".

const ROOT = join(__dirname, "..");
const APP_DIRS = ["app", "src"];
const FORBIDDEN_IMPORTS = [
  /from\s+["']@testing-library\//,
  /require\(\s*["']@testing-library\//,
  /from\s+["']@jest\/globals["']/,
  /from\s+["']jest-expo["']/,
];
const TEST_FILE = /\.(test|spec)\.[jt]sx?$/;

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((entry) => {
    const full = join(dir, entry);
    return statSync(full).isDirectory() ? walk(full) : [full];
  });
}

describe("code applicatif", () => {
  const files = APP_DIRS.flatMap((dir) => walk(join(ROOT, dir))).filter(
    (file) => /\.[jt]sx?$/.test(file),
  );

  it("contient au moins un fichier à vérifier", () => {
    expect(files.length).toBeGreaterThan(0);
  });

  it("ne contient aucun fichier de test dans app/ ou src/", () => {
    const testFiles = files
      .filter((file) => TEST_FILE.test(file))
      .map((file) => relative(ROOT, file));
    expect(testFiles).toEqual([]);
  });

  it("n'importe ni testing-library, ni jest, ni jest-expo", () => {
    const offenders = files
      .filter((file) => {
        const source = readFileSync(file, "utf8");
        return FORBIDDEN_IMPORTS.some((pattern) => pattern.test(source));
      })
      .map((file) => relative(ROOT, file));
    expect(offenders).toEqual([]);
  });
});
