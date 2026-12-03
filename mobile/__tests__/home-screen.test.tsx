import { fireEvent, render } from "@testing-library/react-native";
import { describe, expect, it, jest } from "@jest/globals";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import HomeScreen from "../app/index";
import type { Provider } from "../src/api/client";

jest.mock("../src/api/client", () => ({
  fetchProviders: jest.fn(async (): Promise<Provider[]> => []),
}));

const mockPush = jest.fn();

jest.mock("react-native-safe-area-context", () => ({
  useSafeAreaInsets: () => ({ top: 0, bottom: 0, left: 0, right: 0 }),
}));

jest.mock("expo-router", () => ({
  useRouter: () => ({ push: mockPush }),
}));

jest.mock("lucide-react-native", () => {
  const React = jest.requireActual<typeof import("react")>("react");
  const ReactNative =
    jest.requireActual<typeof import("react-native")>("react-native");
  const Icon = () => React.createElement(ReactNative.Text);
  return {
    Accessibility: Icon,
    BookOpen: Icon,
    Hammer: Icon,
    Leaf: Icon,
    MapPin: Icon,
    Search: Icon,
    Star: Icon,
    Truck: Icon,
    Wrench: Icon,
    Zap: Icon,
  };
});

describe("HomeScreen", () => {
  it("shows the local service categories and nearby empty state", async () => {
    const { getByText, getByRole, findByText } = await renderHome();

    expect(getByText("De quel service avez-vous besoin ?")).toBeTruthy();
    expect(
      getByRole("button", { name: "Rechercher : Plomberie" }),
    ).toBeTruthy();
    expect(
      await findByText(
        "Aucun prestataire vérifié dans cette catégorie pour le moment.",
      ),
    ).toBeTruthy();
  });

  it("filters categories as the user searches", async () => {
    const { getByLabelText, getByRole, queryByRole } = await renderHome();
    await fireEvent.changeText(
      getByLabelText("Rechercher un service"),
      "ménage",
    );

    expect(getByRole("button", { name: "Rechercher : Ménage" })).toBeTruthy();
    expect(
      queryByRole("button", { name: "Rechercher : Plomberie" }),
    ).toBeNull();
  });
});

function renderHome() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: Infinity } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <HomeScreen />
    </QueryClientProvider>,
  );
}
