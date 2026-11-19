import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import Settings from "./Settings";

describe("system settings availability", () => {
  it("states that configuration is unavailable instead of presenting unsaved controls", () => {
    render(<MemoryRouter><Settings /></MemoryRouter>);
    expect(screen.getByRole("status")).toHaveTextContent("No changes have been saved");
    expect(screen.queryByRole("button", { name: /save config/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("switch")).not.toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Return to administration" })).toHaveAttribute("href", "/app/admin");
  });
});
