import { render, cleanup } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { AuthContext } from "./AuthContext";
import { SessionProvider } from "./SessionContext";

const legacySocket = vi.hoisted(() => ({
  connect: vi.fn(),
  on: vi.fn(),
  off: vi.fn(),
  disconnect: vi.fn(),
}));

vi.mock("socket.io-client", () => ({ io: vi.fn(() => legacySocket) }));

afterEach(cleanup);

test("signing in does not connect the preserved legacy socket by default", () => {
  render(
    <AuthContext.Provider value={{ user: { id: "synthetic-user" } }}>
      <SessionProvider>
        <span>Preserved session screen</span>
      </SessionProvider>
    </AuthContext.Provider>,
  );

  expect(legacySocket.connect).not.toHaveBeenCalled();
  expect(legacySocket.on).not.toHaveBeenCalled();
});
