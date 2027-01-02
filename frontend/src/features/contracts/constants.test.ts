import { describe, expect, it } from "vitest";
import {
  STATUS_STYLES,
  STATUS_LABELS,
  CONTRACT_STATUS_OPTIONS,
} from "./constants";

describe("Contracts Constants", () => {
  it("should have correct STATUS_STYLES mapping", () => {
    expect(STATUS_STYLES.DRAFT).toContain("bg-muted");
    expect(STATUS_STYLES.PENDING).toContain("bg-warning-subtle");
    expect(STATUS_STYLES.SIGNED).toContain("bg-success-subtle");
    expect(STATUS_STYLES.CANCELED).toContain("bg-destructive-subtle");
  });

  it("should have correct STATUS_LABELS mapping", () => {
    expect(STATUS_LABELS.DRAFT).toBe("Rascunho");
    expect(STATUS_LABELS.PENDING).toBe("Pendente");
    expect(STATUS_LABELS.SIGNED).toBe("Assinado");
    expect(STATUS_LABELS.CANCELED).toBe("Cancelado");
  });

  it("should have correct CONTRACT_STATUS_OPTIONS", () => {
    expect(CONTRACT_STATUS_OPTIONS).toEqual([
      { value: "DRAFT", label: "Rascunho" },
      { value: "PENDING", label: "Pendente" },
      { value: "SIGNED", label: "Assinado" },
      { value: "CANCELED", label: "Cancelado" },
    ]);
  });
});
