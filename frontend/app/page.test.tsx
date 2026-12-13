import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import Home from "./page";

describe("Home", () => {
  it("shows the research-aid notice", () => {
    render(<Home />);
    expect(screen.getByRole("heading", { name: "MACRO EDGE AI" })).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent("Research aid, not financial advice.");
  });
});
