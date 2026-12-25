import "@fontsource-variable/archivo/wdth.css";
import "./styles.css";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createApi } from "./api";
import { App } from "./App";
import { createAuth } from "./auth";
import { loadConfig } from "./config";

const root = createRoot(document.getElementById("root")!);

async function start() {
  const config = await loadConfig();
  const auth = createAuth(config.auth);
  if (!(await auth.ensureSignedIn())) return; // the browser is on its way to the sign-in page

  root.render(
    <StrictMode>
      <QueryClientProvider client={new QueryClient()}>
        <App
          api={createApi(config.apiUrl, auth)}
          isLocal={config.auth === null}
          onSignOut={auth.signOut}
        />
      </QueryClientProvider>
    </StrictMode>,
  );
}

start().catch((error) => {
  console.error(error);
  root.render(
    <main className="start-problem">
      <h1>Resibo couldn't start</h1>
      <p>Sign-in or settings failed to load. Reload the page to try again.</p>
      <button className="button" onClick={() => window.location.assign("/")}>
        Reload
      </button>
    </main>,
  );
});
