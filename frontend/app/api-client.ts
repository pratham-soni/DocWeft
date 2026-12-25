export type KnowledgeBase = { id: number; name: string; source_id: string; source_url: string | null; page_count: number };
export type Page = { id: number; title: string; url: string; updated_at: string };
export type DocumentPage = Page & { markdown: string };
export type Crawl = {
  id: number;
  status: "queued" | "running" | "completed" | "failed" | "interrupted";
  pages_saved: number;
  error: string | null;
};

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, { cache: "no-store", ...options });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : "DocWeft could not complete the request.");
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}
