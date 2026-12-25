// The website asks for its settings when it opens, so the same build works on your computer and on
// AWS. scripts/deploy.sh writes the AWS version of this file.

export interface AuthConfig {
  authority: string;
  clientId: string;
  signInUrl: string;
}

export interface AppConfig {
  apiUrl: string;
  auth: AuthConfig | null; // null means local mode, which has no sign-in
}

export async function loadConfig(): Promise<AppConfig> {
  const response = await fetch("/config.json");
  if (!response.ok) throw new Error("config.json is missing");
  return response.json();
}
