import { HttpResponse, http } from "msw";
import { getAuthMock } from "@/api/generated/v1/endpoints/auth/auth.msw";
import { getClientsMock } from "@/api/generated/v1/endpoints/clients/clients.msw";
import { getContractsMock } from "@/api/generated/v1/endpoints/contracts/contracts.msw";
import { getDashboardMock } from "@/api/generated/v1/endpoints/dashboard/dashboard.msw";
import { getFinancesMock } from "@/api/generated/v1/endpoints/finances/finances.msw";
import { getLogisticsMock } from "@/api/generated/v1/endpoints/logistics/logistics.msw";
import { getNotificationsMock } from "@/api/generated/v1/endpoints/notifications/notifications.msw";
import { getSchedulerMock } from "@/api/generated/v1/endpoints/scheduler/scheduler.msw";
import { getSuppliersMock } from "@/api/generated/v1/endpoints/suppliers/suppliers.msw";
import { getWeddingsMock } from "@/api/generated/v1/endpoints/weddings/weddings.msw";

export const handlers = [
  http.options("*", ({ request }) => {
    return new HttpResponse(null, {
      status: 204,
      headers: {
        "Access-Control-Allow-Origin": request.headers.get("origin") ?? "*",
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers":
          request.headers.get("access-control-request-headers") ?? "*",
      },
    });
  }),
  ...getAuthMock(),
  ...getClientsMock(),
  ...getContractsMock(),
  ...getDashboardMock(),
  ...getFinancesMock(),
  ...getLogisticsMock(),
  ...getNotificationsMock(),
  ...getSchedulerMock(),
  ...getSuppliersMock(),
  ...getWeddingsMock(),
];
