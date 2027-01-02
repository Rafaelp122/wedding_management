import { describe, expect, it } from "vitest";
import {
  getWeddingStatusInfo,
  getWeddingStatusLabel,
  getWeddingStatusBadgeStyle,
  calculateChecklistPercentage,
} from "@/features/weddings/utils/wedding-status";
import { WeddingStatusEnum } from "@/api/generated/v1/models/weddingStatusEnum";

describe("getWeddingStatusInfo", () => {
  it('returns "Proposta" for PROPOSAL status', () => {
    const info = getWeddingStatusInfo(WeddingStatusEnum.PROPOSAL);
    expect(info.label).toBe("Proposta");
    expect(info.variant).toBe("outline");
  });

  it('returns "Planejamento" for PLANNING status', () => {
    const info = getWeddingStatusInfo(WeddingStatusEnum.PLANNING);
    expect(info.label).toBe("Planejamento");
    expect(info.variant).toBe("default");
  });

  it('returns "Em Andamento" for IN_PROGRESS status', () => {
    const info = getWeddingStatusInfo(WeddingStatusEnum.IN_PROGRESS);
    expect(info.label).toBe("Em Andamento");
    expect(info.variant).toBe("default");
  });

  it('returns "Concluído" for COMPLETED status', () => {
    const info = getWeddingStatusInfo(WeddingStatusEnum.COMPLETED);
    expect(info.label).toBe("Concluído");
    expect(info.variant).toBe("secondary");
  });

  it('returns "Cancelado" for CANCELED status', () => {
    const info = getWeddingStatusInfo(WeddingStatusEnum.CANCELED);
    expect(info.label).toBe("Cancelado");
    expect(info.variant).toBe("destructive");
  });

  it("falls back to IN_PROGRESS for undefined status", () => {
    const info = getWeddingStatusInfo(undefined);
    expect(info.label).toBe("Em Andamento");
  });

  it("falls back to IN_PROGRESS for unknown status", () => {
    const info = getWeddingStatusInfo("UNKNOWN" as unknown as WeddingStatusEnum);
    expect(info.label).toBe("Em Andamento");
  });
});

describe("getWeddingStatusLabel", () => {
  it("returns Proposta label for PROPOSAL status", () => {
    expect(getWeddingStatusLabel(WeddingStatusEnum.PROPOSAL)).toBe("Proposta");
  });

  it("returns Planejamento label for PLANNING status", () => {
    expect(getWeddingStatusLabel(WeddingStatusEnum.PLANNING)).toBe("Planejamento");
  });

  it("returns the label for a valid status", () => {
    expect(getWeddingStatusLabel(WeddingStatusEnum.COMPLETED)).toBe("Concluído");
  });

  it("returns IN_PROGRESS label for undefined", () => {
    expect(getWeddingStatusLabel(undefined)).toBe("Em Andamento");
  });
});

describe("getWeddingStatusBadgeStyle", () => {
  it("returns info token classes for PROPOSAL", () => {
    const style = getWeddingStatusBadgeStyle(WeddingStatusEnum.PROPOSAL);
    expect(style.className).toContain("bg-info-subtle");
    expect(style.dotClassName).toBe("bg-info");
  });

  it("returns primary token classes for PLANNING", () => {
    const style = getWeddingStatusBadgeStyle(WeddingStatusEnum.PLANNING);
    expect(style.className).toContain("bg-primary/10");
    expect(style.dotClassName).toBe("bg-primary");
  });

  it("returns warning token classes for IN_PROGRESS", () => {
    const style = getWeddingStatusBadgeStyle(WeddingStatusEnum.IN_PROGRESS);
    expect(style.className).toContain("bg-warning-subtle");
    expect(style.dotClassName).toBe("bg-warning");
  });

  it("returns success token classes and check icon for COMPLETED", () => {
    const style = getWeddingStatusBadgeStyle(WeddingStatusEnum.COMPLETED);
    expect(style.className).toContain("bg-success-subtle");
    expect(style.icon).toBe("check");
  });

  it("returns destructive token classes for CANCELED", () => {
    const style = getWeddingStatusBadgeStyle(WeddingStatusEnum.CANCELED);
    expect(style.className).toContain("bg-destructive-subtle");
    expect(style.dotClassName).toBe("bg-destructive");
  });

  it("falls back to IN_PROGRESS for unknown status", () => {
    const style = getWeddingStatusBadgeStyle("UNKNOWN" as unknown as WeddingStatusEnum);
    expect(style.className).toContain("bg-warning-subtle");
  });
});

describe("calculateChecklistPercentage", () => {
  it("returns 0 if total is 0", () => {
    expect(calculateChecklistPercentage(5, 0)).toBe(0);
  });

  it("returns 0 if total is negative", () => {
    expect(calculateChecklistPercentage(5, -1)).toBe(0);
  });

  it("calculates percentage correctly and rounds it", () => {
    expect(calculateChecklistPercentage(1, 3)).toBe(33);
    expect(calculateChecklistPercentage(2, 3)).toBe(67);
    expect(calculateChecklistPercentage(5, 10)).toBe(50);
  });
});
