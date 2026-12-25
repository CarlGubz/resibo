// Talks to the FastAPI backend. These types mirror backend/src/resibo/schemas.py.

import type { Auth } from "./auth";

export const CATEGORIES = [
  "groceries",
  "dining",
  "transport",
  "utilities",
  "health",
  "shopping",
  "other",
] as const;
export type Category = (typeof CATEGORIES)[number];

export interface Receipt {
  id: string;
  filename: string;
  status: "reading" | "ready" | "failed";
  failure_reason: string | null;
  vendor: string | null;
  total: string | null; // money stays text, because JavaScript numbers can't hold cents exactly
  purchased_on: string | null;
  category: Category;
  created_at: string;
}

export interface ReceiptEvent {
  function: string;
  at: string;
}

export interface ReceiptDetail extends Receipt {
  file_url: string;
  events: ReceiptEvent[];
}

export interface ReceiptEdit {
  vendor: string;
  total: string;
  purchased_on: string;
  category: Category;
}

export interface Summary {
  month: string;
  currency: string;
  total: string;
  receipt_count: number;
  by_category: { category: Category; total: string }[];
}

interface ReceiptCreated {
  receipt: Receipt;
  upload: { url: string; fields: Record<string, string> };
}

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const ACCEPTED_TYPES = ["image/jpeg", "image/png", "application/pdf"];

/** Says what is wrong with a file before it is sent, or null when it is fine. */
export function checkFile(file: File): string | null {
  if (!ACCEPTED_TYPES.includes(file.type)) {
    return `${file.name} can't be read. Use a JPG, a PNG or a one-page PDF.`;
  }
  if (file.size > MAX_UPLOAD_BYTES) return `${file.name} is over the 10 MB limit.`;
  if (file.size === 0) return `${file.name} is empty.`;
  return null;
}

export type Api = ReturnType<typeof createApi>;

export function createApi(baseUrl: string, auth: Auth) {
  async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers: Record<string, string> = {};
    const token = await auth.getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    if (body !== undefined) headers["Content-Type"] = "application/json";

    const response = await fetch(`${baseUrl}/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (response.status === 401) {
      await auth.signIn();
      throw new Error("Your session ended. Sign in again.");
    }
    if (!response.ok) {
      const { detail } = await response.json().catch(() => ({ detail: null }));
      throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status}).`);
    }
    return response.status === 204 ? (undefined as T) : response.json();
  }

  const deleteReceipt = (id: string) => request<void>("DELETE", `/receipts/${id}`);

  return {
    async getMonth(month: string) {
      const [receipts, summary] = await Promise.all([
        request<Receipt[]>("GET", `/receipts?month=${month}`),
        request<Summary>("GET", `/summary?month=${month}`),
      ]);
      return { receipts, summary };
    },
    getReceipt: (id: string) => request<ReceiptDetail>("GET", `/receipts/${id}`),
    updateReceipt: (id: string, edit: ReceiptEdit) =>
      request<ReceiptDetail>("PATCH", `/receipts/${id}`, edit),
    deleteReceipt,

    /** Two steps: ask our API for a signed link, then send the file straight to storage. */
    async upload(file: File): Promise<Receipt> {
      const { receipt, upload } = await request<ReceiptCreated>("POST", "/receipts", {
        filename: file.name,
        content_type: file.type,
        size: file.size,
      });
      const form = new FormData();
      for (const [name, value] of Object.entries(upload.fields)) form.append(name, value);
      form.append("file", file); // S3 ignores anything that comes after the file

      const sent = await fetch(upload.url, { method: "POST", body: form }).catch(() => null);
      if (!sent?.ok) {
        await deleteReceipt(receipt.id).catch(() => {}); // the nightly clean-up is the safety net
        throw new Error(`${file.name} didn't upload. Check your connection and try again.`);
      }
      return receipt;
    },
  };
}
