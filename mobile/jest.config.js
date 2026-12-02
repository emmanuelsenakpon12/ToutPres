module.exports = {
  preset: "jest-expo",
  testMatch: ["**/?(*.)+(spec|test).[jt]s?(x)"],
  // Délai configuré ici, pas dans chaque test : le premier lancement à froid
  // de Jest peut dépasser le délai par défaut de 5 secondes.
  testTimeout: 30000,
  collectCoverageFrom: ["app/**/*.{ts,tsx}", "src/**/*.{ts,tsx}", "!**/*.d.ts"],
};
