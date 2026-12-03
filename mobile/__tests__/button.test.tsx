import { fireEvent, render } from "@testing-library/react-native";
import { describe, expect, it, jest } from "@jest/globals";

import { Button, ButtonLink } from "../src/ui/Button";

const mockPush = jest.fn();

jest.mock("expo-router", () => ({
  useRouter: () => ({ push: mockPush }),
}));

describe("Button", () => {
  it("calls onPress when tapped", async () => {
    const onPress = jest.fn();
    const { getByRole } = await render(
      <Button label="Continuer" onPress={onPress} />,
    );

    fireEvent.press(getByRole("button", { name: "Continuer" }));

    expect(onPress).toHaveBeenCalledTimes(1);
  });

  it("does not fire when disabled", async () => {
    const onPress = jest.fn();
    const { getByRole } = await render(
      <Button label="Envoyer" onPress={onPress} disabled />,
    );

    fireEvent.press(getByRole("button", { name: "Envoyer" }));

    expect(onPress).not.toHaveBeenCalled();
  });
});

describe("ButtonLink", () => {
  it("navigates to its route when tapped", async () => {
    mockPush.mockClear();
    const { getByRole } = await render(
      <ButtonLink href="/auth" label="Se connecter" variant="primary" />,
    );

    fireEvent.press(getByRole("button", { name: "Se connecter" }));

    expect(mockPush).toHaveBeenCalledWith("/auth");
  });
});
