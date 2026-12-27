import { HttpResponse } from "msw";
import { toast } from "sonner";
import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { act, renderHook, server, waitFor } from "@/test-utils";
import { useContractUploadForm } from "./useContractUploadForm";
import { getSuppliersListMockHandler } from "@/api/generated/v1/endpoints/suppliers/suppliers.msw";
import {
  getContractsListMockHandler,
  getContractsCreateFullMockHandler,
  getContractsUploadUrlMockHandler,
} from "@/api/generated/v1/endpoints/contracts/contracts.msw";
import { getFinancesCategoriesListMockHandler } from "@/api/generated/v1/endpoints/finances/finances.msw";
import { getLogisticsItemsListMockHandler } from "@/api/generated/v1/endpoints/logistics/logistics.msw";

describe("useContractUploadForm", () => {
  const weddingUuid = "wedding-1";
  const onOpenChange = vi.fn();
  const onSuccess = vi.fn();

  const mockSupplier = {
    uuid: "supplier-1",
    name: "Fornecedor Teste",
  };

  const mockContract = {
    uuid: "contract-parent",
    name: "Contrato Pai",
  };

  const mockCategory = {
    uuid: "category-1",
    name: "Decoração",
  };

  const mockUnlinkedItem = {
    uuid: "item-unlinked-1",
    name: "Mesa Redonda",
    quantity: 10,
    scope_status: "INCLUDED",
  };

  const mockDiscardedItem = {
    uuid: "item-discarded-1",
    name: "Item Descartado",
    quantity: 2,
    scope_status: "DISCARDED",
  };

  beforeEach(() => {
    vi.clearAllMocks();
    server.use(
      getSuppliersListMockHandler({ items: [mockSupplier as any], count: 1 }),
      getContractsListMockHandler({ items: [mockContract as any], count: 1 }),
      getFinancesCategoriesListMockHandler({ items: [mockCategory as any], count: 1 }),
      getLogisticsItemsListMockHandler({
        items: [mockUnlinkedItem as any, mockDiscardedItem as any],
        count: 2,
      }),
      getContractsCreateFullMockHandler({ uuid: "contract-new" } as any),
      getContractsUploadUrlMockHandler({
        upload_url: "https://r2.example.com/upload",
        object_key: "r2-file-key",
      } as any),
    );
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("fetches data and initializes form with defaults filtering discarded items", async () => {
    const { result } = renderHook(() =>
      useContractUploadForm({
        weddingUuid,
        onOpenChange,
        onSuccess,
      }),
    );

    expect(result.current.form.getValues()).toMatchObject({
      wedding: weddingUuid,
      supplier: "",
      name: "",
      status: "DRAFT",
    });

    await waitFor(() => {
      expect(result.current.suppliers).toHaveLength(1);
      expect(result.current.categories).toHaveLength(1);
      expect(result.current.unlinkedItems).toHaveLength(1);
      expect(result.current.unlinkedItems[0].uuid).toBe("item-unlinked-1");
    });
  });

  it("blocks submit with error toast when expense is enabled without category", async () => {
    let called = false;
    server.use(
      getContractsCreateFullMockHandler(async () => {
        called = true;
        return { uuid: "contract-new" } as any;
      }),
    );

    const { result } = renderHook(() =>
      useContractUploadForm({
        weddingUuid,
        onOpenChange,
        onSuccess,
      }),
    );

    await act(async () => {
      await result.current.onSubmit({
        wedding: weddingUuid,
        supplier: "supplier-1",
        name: "Contrato Sem Categoria",
        total_amount: 1000,
        status: "DRAFT",
      });
    });

    expect(called).toBe(false);
    expect(toast.error).toHaveBeenCalledWith(
      "Selecione a categoria da despesa ou desmarque a criação automática.",
    );
  });

  it("resets form, file, drafts, selected existing items, and expense fields on close", async () => {
    let submittedPayload: unknown;
    server.use(
      getContractsCreateFullMockHandler(async ({ request }) => {
        submittedPayload = await request.json();
        return { uuid: "contract-new" } as any;
      }),
    );

    const { result } = renderHook(() =>
      useContractUploadForm({
        weddingUuid,
        onOpenChange,
        onSuccess,
      }),
    );

    const file = new File(["test"], "test.pdf", { type: "application/pdf" });
    act(() => {
      result.current.setSelectedFile(file);
      result.current.setItemDrafts([
        { key: "1", name: "Item 1", quantity: 2, acquisition_status: "PENDING" },
      ]);
      result.current.setSelectedExistingItemUuids(["item-unlinked-1"]);
      result.current.handleExpenseChange({
        checked: true,
        category: "cat-1",
        numInstallments: 5,
        firstDueDate: "2026-12-01",
      });
    });

    expect(result.current.selectedFile).toBe(file);
    expect(result.current.itemDrafts).toHaveLength(1);
    expect(result.current.selectedExistingItemUuids).toEqual(["item-unlinked-1"]);

    act(() => {
      result.current.handleOpenChange(false);
    });

    expect(onOpenChange).toHaveBeenCalledWith(false);
    expect(result.current.selectedFile).toBeNull();
    expect(result.current.itemDrafts).toEqual([]);
    expect(result.current.selectedExistingItemUuids).toEqual([]);

    // Após reset, despesa volta marcada porém sem categoria — deve bloquear submit
    await act(async () => {
      await result.current.onSubmit({
        wedding: weddingUuid,
        supplier: "supplier-1",
        name: "Test",
        total_amount: 100,
        status: "DRAFT",
      });
    });
    expect(toast.error).toHaveBeenCalledWith(
      "Selecione a categoria da despesa ou desmarque a criação automática.",
    );

    // Desmarcando a criação de despesa, permite enviar sem categoria
    act(() => {
      result.current.handleExpenseChange({
        checked: false,
        category: "",
        numInstallments: 1,
        firstDueDate: "2026-12-01",
      });
    });

    await act(async () => {
      await result.current.onSubmit({
        wedding: weddingUuid,
        supplier: "supplier-1",
        name: "Test",
        total_amount: 100,
        status: "DRAFT",
      });
    });

    expect(submittedPayload).toMatchObject({
      create_expense: false,
      expense_category: null,
      expense_num_installments: null,
      expense_first_due_date: null,
      existing_item_uuids: [],
    });
  });

  it("submits form data with new drafts, existing items, and expense", async () => {
    let submittedPayload: unknown;
    server.use(
      getContractsCreateFullMockHandler(async ({ request }) => {
        submittedPayload = await request.json();
        return { uuid: "contract-new" } as any;
      }),
    );

    const { result } = renderHook(() =>
      useContractUploadForm({
        weddingUuid,
        onOpenChange,
        onSuccess,
      }),
    );

    act(() => {
      result.current.handleExpenseChange({
        checked: true,
        category: "category-1",
        numInstallments: 3,
        firstDueDate: "2026-09-01",
      });
      result.current.setItemDrafts([
        { key: "1", name: "Mesas", quantity: 10, acquisition_status: "PENDING" },
      ]);
      result.current.setSelectedExistingItemUuids(["item-unlinked-1"]);
    });

    const formData = {
      wedding: weddingUuid,
      supplier: "supplier-1",
      name: "Novo Contrato",
      total_amount: 5000,
      status: "DRAFT" as const,
      description: "Descrição",
      parent: null,
    };

    await act(async () => {
      await result.current.onSubmit(formData);
    });

    await waitFor(() => {
      expect(toast.success).toHaveBeenCalledWith("Contrato criado com sucesso!");
      expect(onSuccess).toHaveBeenCalled();
    });

    expect(submittedPayload).toMatchObject({
      wedding: weddingUuid,
      supplier: "supplier-1",
      name: "Novo Contrato",
      total_amount: 5000,
      items: [
        {
          name: "Mesas",
          quantity: 10,
          acquisition_status: "PENDING",
        },
      ],
      existing_item_uuids: ["item-unlinked-1"],
      create_expense: true,
      expense_category: "category-1",
      expense_num_installments: 3,
      expense_first_due_date: "2026-09-01",
      pdf_file_key: null,
    });
  });

  it("uploads file to R2 when selectedFile exists", async () => {
    let uploadUrlRequested = false;
    let submittedPayload: Record<string, unknown> | undefined;

    server.use(
      getContractsUploadUrlMockHandler(() => {
        uploadUrlRequested = true;
        return {
          upload_url: "https://r2.example.com/upload",
          object_key: "uploaded-pdf-key",
        } as any;
      }),
      getContractsCreateFullMockHandler(async ({ request }) => {
        submittedPayload = (await request.json()) as unknown as Record<string, unknown>;
        return { uuid: "contract-new" } as any;
      }),
    );

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
    } as Response);
    vi.stubGlobal("fetch", mockFetch);

    const { result } = renderHook(() =>
      useContractUploadForm({
        weddingUuid,
        onOpenChange,
        onSuccess,
      }),
    );

    const file = new File(["pdf data"], "doc.pdf", { type: "application/pdf" });
    act(() => {
      result.current.setSelectedFile(file);
      result.current.handleExpenseChange({
        checked: false,
        category: "",
        numInstallments: 1,
        firstDueDate: "2026-09-01",
      });
    });

    const formData = {
      wedding: weddingUuid,
      supplier: "supplier-1",
      name: "Contrato com PDF",
      total_amount: 3000,
      status: "DRAFT" as const,
      description: "",
      parent: null,
    };

    await act(async () => {
      await result.current.onSubmit(formData);
    });

    await waitFor(() => {
      expect(uploadUrlRequested).toBe(true);
      expect(toast.success).toHaveBeenCalled();
    });

    expect(submittedPayload?.pdf_file_key).toBe("uploaded-pdf-key");
  });

  it("handles errors during submission", async () => {
    server.use(
      getContractsCreateFullMockHandler(() => {
        throw HttpResponse.json({ detail: "Erro interno" }, { status: 500 });
      }),
    );

    const { result } = renderHook(() =>
      useContractUploadForm({
        weddingUuid,
        onOpenChange,
        onSuccess,
      }),
    );

    act(() => {
      result.current.handleExpenseChange({
        checked: false,
        category: "",
        numInstallments: 1,
        firstDueDate: "2026-09-01",
      });
    });

    const formData = {
      wedding: weddingUuid,
      supplier: "supplier-1",
      name: "Contrato com Erro",
      total_amount: 1000,
      status: "DRAFT" as const,
      description: "",
      parent: null,
    };

    await act(async () => {
      await result.current.onSubmit(formData);
    });

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalledWith("Erro interno");
    });
  });

  it("suggests contract total_amount from selected existing items and drafts with estimated_unit_price", async () => {
    server.use(
      getLogisticsItemsListMockHandler({
        items: [
          {
            uuid: "item-priced-1",
            name: "Cadeiras",
            quantity: 100,
            estimated_unit_price: "18.00",
            scope_status: "INCLUDED",
          } as any,
        ],
        count: 1,
      }),
    );

    const { result } = renderHook(() =>
      useContractUploadForm({
        weddingUuid,
        onOpenChange,
        onSuccess,
      }),
    );

    await waitFor(() => {
      expect(result.current.unlinkedItems).toHaveLength(1);
    });

    act(() => {
      result.current.setSelectedExistingItemUuids(["item-priced-1"]);
      result.current.setItemDrafts([
        {
          key: "draft-1",
          name: "Sousplat",
          quantity: 50,
          estimated_unit_price: 10,
          acquisition_status: "PENDING",
        },
      ]);
    });

    await waitFor(() => {
      expect(result.current.form.getValues("total_amount")).toBe(2300);
    });
  });
});
