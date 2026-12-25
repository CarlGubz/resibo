import { afterEach, expect, it, vi } from "vitest";
import { checkFile, createApi } from "./api";
import type { Auth } from "./auth";

const auth: Auth = {
  ensureSignedIn: async () => true,
  getToken: async () => "token-123",
  signIn: vi.fn(async () => {}),
  signOut: async () => {},
};
const photo = new File(["x"], "lunch.jpg", { type: "image/jpeg" });
const created = {
  receipt: { id: "r1" },
  upload: { url: "https://bucket.example/", fields: { key: "receipts/r1.jpg" } },
};

function mockFetch(...responses: Response[]) {
  const mock = vi.fn<typeof fetch>();
  for (const response of responses) mock.mockResolvedValueOnce(response);
  vi.stubGlobal("fetch", mock);
  return mock;
}
afterEach(() => vi.unstubAllGlobals());

it("sends the token to our API, but never to storage", async () => {
  const mock = mockFetch(Response.json(created, { status: 201 }), new Response(null, { status: 204 }));
  await createApi("https://api.example", auth).upload(photo);

  expect(mock.mock.calls[0]?.[1]?.headers).toMatchObject({ Authorization: "Bearer token-123" });
  const [url, options] = mock.mock.calls[1]!;
  expect(url).toBe("https://bucket.example/");
  expect(options?.headers).toBeUndefined();
  expect([...(options?.body as FormData).keys()]).toEqual(["key", "file"]);
});

it("removes the reserved receipt when the file doesn't arrive", async () => {
  const mock = mockFetch(
    Response.json(created, { status: 201 }),
    new Response("denied", { status: 403 }),
    new Response(null, { status: 204 }),
  );
  await expect(createApi("https://api.example", auth).upload(photo)).rejects.toThrow("didn't upload");
  expect(mock.mock.calls[2]?.[0]).toBe("https://api.example/api/receipts/r1");
  expect(mock.mock.calls[2]?.[1]?.method).toBe("DELETE");
});

it("asks for sign-in when the session has ended", async () => {
  mockFetch(new Response(null, { status: 401 }));
  await expect(createApi("https://api.example", auth).getReceipt("r1")).rejects.toThrow("Sign in");
  expect(auth.signIn).toHaveBeenCalled();
});

it("explains why a file can't be used", () => {
  expect(checkFile(photo)).toBeNull();
  expect(checkFile(new File(["x"], "a.heic", { type: "image/heic" }))).toContain("JPG");
  expect(checkFile(new File([], "a.png", { type: "image/png" }))).toContain("empty");
});
