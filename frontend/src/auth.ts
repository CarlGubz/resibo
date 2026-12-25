// Signing in happens on Amazon Cognito's own page, so this website never sees a password.
// Azure counterpart: Microsoft Entra External ID.

import { UserManager, WebStorageStateStore } from "oidc-client-ts";
import type { AuthConfig } from "./config";

export interface Auth {
  /** Returns true once someone is signed in. Otherwise the browser leaves for the sign-in page. */
  ensureSignedIn(): Promise<boolean>;
  getToken(): Promise<string | null>;
  signIn(): Promise<void>;
  signOut(): Promise<void>;
}

const noAuth: Auth = {
  ensureSignedIn: async () => true,
  getToken: async () => null,
  signIn: async () => {},
  signOut: async () => {},
};

export function createAuth(config: AuthConfig | null): Auth {
  if (!config) return noAuth;

  const homeUrl = `${window.location.origin}/`;
  const manager = new UserManager({
    authority: config.authority,
    client_id: config.clientId,
    redirect_uri: homeUrl,
    response_type: "code",
    scope: "openid email",
    userStore: new WebStorageStateStore({ store: window.sessionStorage }),
  });

  return {
    async ensureSignedIn() {
      const params = new URLSearchParams(window.location.search);
      if (params.has("code") && params.has("state")) {
        try {
          await manager.signinRedirectCallback();
        } finally {
          window.history.replaceState({}, "", "/"); // the one-time code must not stay in the address
        }
      }
      const user = await manager.getUser();
      if (user && !user.expired) return true;
      await manager.signinRedirect();
      return false;
    },
    async getToken() {
      const user = await manager.getUser();
      return user && !user.expired ? user.access_token : null;
    },
    signIn: () => manager.signinRedirect(),
    async signOut() {
      await manager.removeUser();
      const query = new URLSearchParams({ client_id: config.clientId, logout_uri: homeUrl });
      window.location.assign(`${config.signInUrl}/logout?${query}`);
    },
  };
}
