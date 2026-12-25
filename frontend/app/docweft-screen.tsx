"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { flushSync } from "react-dom";
import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { api, type Crawl, type DocumentPage, type KnowledgeBase, type Page } from "./api-client";
import { baseHref, pageHref } from "./routes";
import { AskDocs, useResponseHistory } from "./ask-docs";
import { isActiveCrawl, pollCrawl } from "./crawl-polling";

const message = (error: unknown) => error instanceof Error ? error.message : "Something went wrong.";

function LibraryIcon({ kind }: { kind: "brand" | "library" | "book" | "collapse" | "expand" }) {
  const paths = {
    brand: "M4 5h6l2 2 2-2h6v13h-6l-2 2-2-2H4z M12 7v13",
    library: "M5 5v14 M10 5v14 M15 6l4 12",
    book: "M6 4h12v16H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M4 16h14 M8 8h6",
    collapse: "m11 6-6 6 6 6 m7-12-6 6 6 6",
    expand: "m6 6 6 6-6 6 m7-12 6 6-6 6",
  };
  return <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    <path d={paths[kind]} />
  </svg>;
}

export function DocWeftScreen({ knowledgeBaseId = null, pageId = null }: {
  knowledgeBaseId?: number | null;
  pageId?: number | null;
}) {
  const router = useRouter();
  const [bases, setBases] = useState<KnowledgeBase[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [showForm, setShowForm] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState<boolean | null>(null);
  const [mobileLibrary, setMobileLibrary] = useState(false);
  const [libraryPreview, setLibraryPreview] = useState<{ name: string; left: number; top: number } | null>(null);
  const libraryToggle = useRef<HTMLButtonElement>(null);
  const drawerTouch = useRef<{ x: number; y: number } | null>(null);
  const libraryDrawerOpen = mobileLibrary && sidebarOpen === true;
  const [removeTarget, setRemoveTarget] = useState<{ base: KnowledgeBase; open: boolean } | null>(null);
  const selected = bases.find(base => base.id === knowledgeBaseId);

  useEffect(() => {
    const preference = sessionStorage.getItem("docweft-library-open");
    const layout = window.matchMedia("(max-width: 600px)");
    const syncLayout = () => setMobileLibrary(layout.matches);
    syncLayout();
    setSidebarOpen(preference === null ? !layout.matches : preference === "true");
    layout.addEventListener("change", syncLayout);
    return () => layout.removeEventListener("change", syncLayout);
  }, []);

  function previewLibraryName(link: HTMLAnchorElement, name: string) {
    if (sidebarOpen !== false) return;
    const rect = link.getBoundingClientRect();
    setLibraryPreview({ name, left: rect.right + 8, top: Math.max(8, Math.min(rect.top, window.innerHeight - 90)) });
  }

  function setLibraryOpen(next: boolean) {
    setLibraryPreview(null);
    setSidebarOpen(next);
    sessionStorage.setItem("docweft-library-open", String(next));
  }

  function dismissLibraryDrawer() {
    setLibraryOpen(false);
    libraryToggle.current?.focus({ preventScroll: true });
  }

  function closeMobileLibrary() {
    if (mobileLibrary) setLibraryOpen(false);
  }

  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    setError("");
    setLoading(true);
    api<KnowledgeBase[]>("/knowledge-bases", { signal }).then(library => {
      if (!signal.aborted) setBases(library);
    }).catch(err => {
      if (!signal.aborted) setError(message(err));
    }).finally(() => {
      if (!signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [loadAttempt]);

  return (
    <div className={sidebarOpen === null ? "shell sidebar-default" : sidebarOpen ? "shell" : "shell sidebar-collapsed"}>
      <aside className="sidebar" id="library-sidebar" aria-label="Knowledge base library"
        role={libraryDrawerOpen ? "dialog" : undefined} aria-modal={libraryDrawerOpen || undefined}
        onTouchStart={event => {
          const touch = event.touches[0];
          drawerTouch.current = libraryDrawerOpen && event.touches.length === 1 && touch.clientX > 18
            ? { x: touch.clientX, y: touch.clientY } : null;
        }}
        onTouchCancel={() => { drawerTouch.current = null; }}
        onTouchEnd={event => {
          const start = drawerTouch.current;
          drawerTouch.current = null;
          const touch = event.changedTouches[0];
          if (!libraryDrawerOpen || !start || !touch) return;
          const distance = start.x - touch.clientX;
          if (distance > 56 && Math.abs(touch.clientY - start.y) < distance * 0.65) dismissLibraryDrawer();
        }}
        onKeyDown={event => {
          if (event.key === "Escape") setLibraryPreview(null);
          if (libraryDrawerOpen && event.key === "Escape") {
            event.preventDefault();
            dismissLibraryDrawer();
          }
        }}>
        <Link className="brand" href="/" aria-label="DocWeft home" title="DocWeft home" onClick={closeMobileLibrary}>
          <span className="brand-icon"><LibraryIcon kind="brand" /></span>
          <span className="library-label">DocWeft</span>
        </Link>
        <nav id="library-links" className="sidebar-body" aria-label="Workspace" onScroll={() => setLibraryPreview(null)}>
          <Link href="/" className={knowledgeBaseId === null ? "nav-item current" : "nav-item"}
            aria-current={knowledgeBaseId === null ? "page" : undefined}
            aria-label="Knowledge bases" title="Knowledge bases" onClick={closeMobileLibrary}>
            <LibraryIcon kind="library" /><span className="library-label">Knowledge bases</span>
          </Link>
          {bases.map(base => (
            <Link key={base.id} href={baseHref(base.id)}
              className={knowledgeBaseId === base.id ? "nav-base current" : "nav-base"}
              aria-current={knowledgeBaseId === base.id ? (pageId === null ? "page" : "location") : undefined}
              aria-label={base.name} title={sidebarOpen === false ? undefined : base.name}
              onMouseEnter={event => previewLibraryName(event.currentTarget, base.name)}
              onMouseLeave={() => setLibraryPreview(null)}
              onFocus={event => previewLibraryName(event.currentTarget, base.name)}
              onBlur={() => setLibraryPreview(null)}
              onClick={() => { setLibraryPreview(null); closeMobileLibrary(); }}>
              <LibraryIcon kind="book" /><span className="library-label">{base.name}</span>
            </Link>
          ))}
        </nav>
        <button type="button" ref={libraryToggle} className="sidebar-toggle" onClick={() => setLibraryOpen(!sidebarOpen)}
          aria-controls="library-links" aria-expanded={sidebarOpen ?? undefined}
          aria-label={sidebarOpen === false ? "Expand library" : "Collapse library"}
          title={sidebarOpen === false ? "Expand library" : "Collapse library"}>
          <LibraryIcon kind={sidebarOpen === false ? "expand" : "collapse"} />
        </button>
      </aside>
      {libraryPreview && <div className="saved-question-tooltip library-name-tooltip" aria-hidden="true"
        style={{left: libraryPreview.left, top: libraryPreview.top}}>{libraryPreview.name}</div>}
      {mobileLibrary && <button type="button" className="library-scrim" tabIndex={-1}
        data-open={libraryDrawerOpen} aria-hidden={!libraryDrawerOpen} disabled={!libraryDrawerOpen}
        aria-label="Close library" onClick={dismissLibraryDrawer} />}

      <main className="main" inert={libraryDrawerOpen || undefined}>
        <header className="topbar">
          <Link className="crumb" href="/">Knowledge bases</Link>
          {selected && <Link className="crumb trail" href={baseHref(selected.id)} title={selected.name}>{selected.name}</Link>}
          <ThemeSwitch />
        </header>
        <div className="content">
          {loading ? <div className="panel empty" role="status">Loading your library…</div> : error ? (
            <div className="notice error" role="alert">{error} <button onClick={() => setLoadAttempt(value => value + 1)}>Retry</button></div>
          ) : knowledgeBaseId !== null ? (
            selected ? <Workspace key={selected.id} base={selected} pageId={pageId} onRemove={() => setRemoveTarget({ base: selected, open: true })} onRename={name => {
              setBases(current => current.map(base => base.id === selected.id ? { ...base, name } : base));
            }} />
              : <section className="panel empty"><h1>Knowledge base not found</h1>
                  <p>It may have been removed.</p><Link className="button-link" href="/">Back to the library</Link>
                </section>
          ) : (
            <>
              <div className="heading">
                <div><span className="eyebrow">Your library</span><h1>Knowledge bases</h1>
                  <p>Collect documentation and keep the extracted pages in one place.</p></div>
                <button className="primary" onClick={() => setShowForm(true)}>＋ New knowledge base</button>
              </div>
              {bases.length ? <div className="cards">{bases.map(base => (
                <article key={base.id} className="panel base-card">
                  <span className="tile" aria-hidden="true">▤</span>
                  <h2><Link className="title-link" href={baseHref(base.id)}>{base.name}</Link></h2>
                  <p>{base.source_url ?? "Atlas SDK sample docs"}</p>
                  <div className="card-footer"><small>{base.page_count} {base.page_count === 1 ? "page" : "pages"}</small>
                    <div className="action-group">
                      <button type="button" className="danger" aria-label={`Remove ${base.name}`} onClick={() => setRemoveTarget({ base, open: true })}>Remove</button>
                      <Link className="button-link" href={baseHref(base.id)}>Open</Link>
                    </div>
                  </div>
                </article>
              ))}</div> : (
                <section className="panel empty">
                  <span className="tile" aria-hidden="true">▤</span><h2>Your library is empty</h2>
                  <p>Add a public documentation URL or explore the bundled sample docs.</p>
                  <button className="primary" onClick={() => setShowForm(true)}>Create knowledge base</button>
                </section>
              )}
            </>
          )}
        </div>
      </main>
      <CreateDialog open={showForm} close={() => setShowForm(false)} onCreate={base => {
        setBases(current => [base, ...current]);
        setShowForm(false);
        router.push(baseHref(base.id));
      }} />
      {removeTarget && <RemoveDialog base={removeTarget.base} open={removeTarget.open}
        close={() => setRemoveTarget({ ...removeTarget, open: false })} onRemove={() => {
          setBases(current => current.filter(base => base.id !== removeTarget.base.id));
          setRemoveTarget({ ...removeTarget, open: false });
          if (knowledgeBaseId === removeTarget.base.id) router.replace("/");
        }} />}

    </div>
  );
}

function RemoveDialog({ base, open, close, onRemove }: {
  base: KnowledgeBase; open: boolean; close: () => void; onRemove: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const dialogRef = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open) {
      setError("");
      setBusy(false);
      if (!dialog.open) dialog.showModal();
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

  async function remove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await api<void>(baseHref(base.id), { method: "DELETE" });
      onRemove();
    } catch (err) {
      setError(message(err));
      setBusy(false);
    }
  }

  return (
    <dialog className="workspace-dialog" aria-labelledby="remove-title" aria-describedby="remove-description" ref={dialogRef}
      onCancel={event => { event.preventDefault(); if (!busy) close(); }}>
      <form onSubmit={remove}>
        <h2 id="remove-title">Remove knowledge base?</h2>
        <p id="remove-description"><strong>{base.name}</strong>, its extracted pages, and its crawl history will be permanently removed from DocWeft.</p>
        {error && <p className="error-text" role="alert">{error}</p>}
        <div className="dialog-actions">
          <button type="button" autoFocus disabled={busy} onClick={close}>Cancel</button>
          <button type="submit" className="danger-primary" disabled={busy}>{busy ? "Removing…" : "Remove knowledge base"}</button>
        </div>
      </form>
    </dialog>
  );
}

function CreateDialog({ open, close, onCreate }: {
  open: boolean; close: () => void; onCreate: (base: KnowledgeBase) => void;
}) {
  const [sample, setSample] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const dialogRef = useRef<HTMLDialogElement>(null);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open) {
      setSample(false);
      setError("");
      formRef.current?.reset();
      if (!dialog.open) dialog.showModal();
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const base = await api<KnowledgeBase>("/knowledge-bases", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: data.get("name")?.toString().trim() || (sample ? "Atlas SDK sample docs" : ""),
          ...(sample ? { source_id: "sample-docs" } : { source_url: data.get("source_url") }),
        }),
      });
      onCreate(base);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog className="workspace-dialog" ref={dialogRef} aria-labelledby="create-title"
      onCancel={event => { event.preventDefault(); if (!busy) close(); }}>
      <form ref={formRef} onSubmit={submit}>
        <h2 id="create-title">New knowledge base</h2>
        <p>Add the starting page for your documentation crawl.</p>
        <label htmlFor="base-name">Name</label>
        <input id="base-name" name="name" placeholder={sample ? "Atlas SDK sample docs" : "My documentation"} required={!sample} maxLength={80} />
        {sample ? (
          <div className="source-choice">
            <strong>Atlas SDK sample docs</strong>
            <small>Four bundled pages. This crawl runs offline.</small>
          </div>
        ) : (
          <>
            <label htmlFor="source-url">Documentation URL</label>
            <input id="source-url" name="source_url" type="url" placeholder="https://example.com/docs/" required maxLength={2048} />
            <small>Public HTTPS pages only. The crawl follows up to 25 pages within this section.</small>
          </>
        )}
        <button type="button" className="inline-link source-toggle" disabled={busy} onClick={() => setSample(value => !value)}>
          {sample ? "Use a website URL" : "Try sample docs"}
        </button>
        {error && <p className="error-text" role="alert">{error}</p>}
        <div className="dialog-actions">
          <button type="button" onClick={close} disabled={busy}>Cancel</button>
          <button type="submit" className="primary" disabled={busy}>{busy ? "Creating…" : "Create knowledge base"}</button>
        </div>
      </form>
    </dialog>
  );
}

function ThemeSwitch() {
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const stored = localStorage.getItem("docweft-theme");
    const preference = window.matchMedia("(prefers-color-scheme: dark)");
    const applyPreference = () => {
      const next = (localStorage.getItem("docweft-theme") ?? (preference.matches ? "dark" : "light")) === "dark";
      setDark(next);
      document.documentElement.dataset.theme = next ? "dark" : "light";
    };
    applyPreference();
    if (!stored) preference.addEventListener("change", applyPreference);
    return () => preference.removeEventListener("change", applyPreference);
  }, []);

  function toggle() {
    const next = !dark;
    setDark(next);
    document.documentElement.dataset.theme = next ? "dark" : "light";
    localStorage.setItem("docweft-theme", next ? "dark" : "light");
  }

  return <button className="theme-switch" type="button" role="switch" aria-checked={dark} onClick={toggle}>
    Dark mode <span className="switch-track" aria-hidden="true" />
  </button>;
}

function EditableTitle({ base, onRename }: { base: KnowledgeBase; onRename: (name: string) => void }) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(base.name);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const editButton = useRef<HTMLButtonElement>(null);
  const request = useRef(false);

  function begin() {
    setName(base.name);
    setError("");
    setEditing(true);
  }

  function close() {
    setEditing(false);
    requestAnimationFrame(() => editButton.current?.focus());
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (request.current || !name.trim()) return;
    if (name.trim() === base.name) { close(); return; }
    request.current = true;
    setBusy(true);
    setError("");
    try {
      const saved = await api<{ id: number; name: string }>(baseHref(base.id), {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
      onRename(saved.name);
      close();
    } catch (err) {
      setError(message(err));
    } finally {
      request.current = false;
      setBusy(false);
    }
  }

  if (!editing) return <div className="workspace-title">
    <h1 onDoubleClick={begin}>{base.name}</h1>
    <button ref={editButton} type="button" onClick={begin} className="quiet-button">Rename</button>
  </div>;
  return <form className="rename-form" onSubmit={save} onKeyDown={event => {
    if (event.key === "Escape" && !busy) { event.preventDefault(); close(); }
  }}>
    <label htmlFor="knowledge-base-name">Knowledge base name</label>
    <div className="action-group">
      <input id="knowledge-base-name" autoFocus required maxLength={80} value={name}
        disabled={busy} onFocus={event => event.currentTarget.select()} onChange={event => setName(event.target.value)} />
      <button className="primary" disabled={busy || !name.trim()}>{busy ? "Saving…" : "Save"}</button>
      <button type="button" disabled={busy} onClick={close}>Cancel</button>
    </div>
    {error && <p className="error-text" role="alert">{error}</p>}
  </form>;
}

function Workspace({ base, pageId, onRemove, onRename }: {
  base: KnowledgeBase; pageId: number | null; onRemove: () => void; onRename: (name: string) => void;
}) {
  const [selectedQuestion, setSelectedQuestion] = useState("");
  const [questionTooltip, setQuestionTooltip] = useState<{ id: number; title: string; left: number; top?: number; bottom?: number; maxHeight?: number } | null>(null);
  const tooltipTimer = useRef<number | undefined>(undefined);

  useEffect(() => {
    function syncQuestion() {
      setSelectedQuestion(window.location.hash);
      setQuestionTooltip(null);
    }
    function dismissTooltip(event: KeyboardEvent) {
      if (event.key === "Escape") setQuestionTooltip(null);
    }
    syncQuestion();
    window.addEventListener("hashchange", syncQuestion);
    window.addEventListener("keydown", dismissTooltip);
    return () => {
      window.clearTimeout(tooltipTimer.current);
      window.removeEventListener("hashchange", syncQuestion);
      window.removeEventListener("keydown", dismissTooltip);
    };
  }, []);

  function showQuestionTooltip(link: HTMLAnchorElement, response: { id: number; question: string }) {
    window.clearTimeout(tooltipTimer.current);
    const label = link.firstElementChild;
    if (!label || label.scrollHeight <= label.clientHeight) {
      setQuestionTooltip(null);
      return;
    }
    const rect = link.getBoundingClientRect();
    const width = window.innerWidth;
    const height = window.innerHeight;
    const spaceBelow = height - rect.bottom;
    const placeToRight = width - rect.right >= 376;
    const placeBelow = spaceBelow >= rect.top;
    setQuestionTooltip({
      id: response.id,
      title: response.question,
      left: placeToRight ? rect.right + 8 : Math.max(8, Math.min(rect.left, width - 368)),
      ...(placeToRight ? { top: Math.max(8, Math.min(rect.top, height * 0.35)) } :
        placeBelow ? { top: rect.bottom + 8, maxHeight: spaceBelow - 16 } :
          { bottom: height - rect.top + 8, maxHeight: rect.top - 16 }),
    });
  }

  function hideQuestionTooltip() {
    window.clearTimeout(tooltipTimer.current);
    tooltipTimer.current = window.setTimeout(() => setQuestionTooltip(null), 220);
  }
  const history = useResponseHistory(base.id);
  const prefix = `/knowledge-bases/${base.id}`;
  const [run, setRun] = useState<Crawl | null>(null);
  const lastRun = useRef<Crawl | null>(null);
  const [finishedRunId, setFinishedRunId] = useState<number>();
  const [pages, setPages] = useState<Page[]>([]);
  const [document, setDocument] = useState<DocumentPage | null>(null);
  const [error, setError] = useState("");
  const [pageError, setPageError] = useState("");
  const [ready, setReady] = useState(false);
  const [starting, setStarting] = useState(false);
  const [retryCount, setRetryCount] = useState(0);
  const active = isActiveCrawl(run);
  const runId = run?.id;
  const visibleDocument = document && document.id === pageId && !pageError ? document : null;
  const reader = useRef<HTMLDivElement>(null);
  const [outline, setOutline] = useState<{ pageId: number; headings: { id: string; title: string; level: number }[] } | null>(null);
  const [expandedPageId, setExpandedPageId] = useState<number | null>(null);
  const expanded = pageId !== null && pageId === expandedPageId;

  const readerComponents = useMemo<Components>(() => ({
    h1: ({ children }) => typeof children === "string" && children.trim() === visibleDocument?.title.trim()
      ? null : <h4 data-heading-level="1">{children}</h4>,
    table: ({ children }) => <div className="table-scroll" tabIndex={0} role="region" aria-label="Scrollable table"><table>{children}</table></div>,
    a: ({ href, children }) => {
      const linked = pages.find(page => page.url === href?.split("#")[0]);
      return linked ? <Link className="inline-link" href={`${pageHref(base.id, linked.id)}#extracted-pages`}>{children}</Link>
        : <span>{children}</span>;
    },
    img: () => null,
  }), [base.id, pages, visibleDocument?.title]);

  useEffect(() => {
    const pane = reader.current;
    if (!visibleDocument || !pane) return;
    const headings = Array.from(pane.querySelectorAll<HTMLElement>("h2, h3, h4, h5, h6"))
      .flatMap((heading, index) => {
        const title = heading.textContent?.trim();
        if (!title) return [];
        const id = `doc-${visibleDocument.id}-heading-${index + 1}`;
        heading.id = id;
        heading.tabIndex = -1;
        return [{ id, title, level: Number(heading.dataset.headingLevel ?? heading.tagName[1]) }];
      });
    setOutline({ pageId: visibleDocument.id, headings });
    const target = window.document.getElementById(window.location.hash.slice(1));
    if (target && pane.contains(target)) target.scrollIntoView({ block: "start" });
  }, [visibleDocument, readerComponents]);
  const headings = visibleDocument && outline?.pageId === visibleDocument.id ? outline.headings : [];
  const firstHeadingLevel = headings.reduce((level, heading) => Math.min(level, heading.level), 6);

  const loadPages = useCallback(async (signal: AbortSignal) => {
    const result = await api<Page[]>(`${prefix}/pages`, { signal });
    if (signal.aborted) return;
    setPages(result);
  }, [prefix]);

  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    Promise.all([
      api<Crawl | null>(`${prefix}/crawls/latest`, { signal }),
      loadPages(signal),
    ]).then(([latest]) => {
      if (!signal.aborted) { setRun(latest); setReady(true); }
    }).catch(err => { if (!signal.aborted) setError(message(err)); });
    return () => controller.abort();
  }, [loadPages, prefix, retryCount]);

  useEffect(() => { lastRun.current = run; }, [run]);

  useEffect(() => {
    const initial = lastRun.current;
    if (!active || !initial || initial.id !== runId) return;
    return pollCrawl(
      initial,
      signal => api<Crawl>(`/crawls/${runId}`, { signal }),
      status => {
        setError("");
        setRun(status);
        if (!isActiveCrawl(status)) setFinishedRunId(status.id);
      },
      err => setError(message(err)),
    );
  }, [active, runId]);

  useEffect(() => {
    if (finishedRunId === undefined || finishedRunId !== runId) return;
    const controller = new AbortController();
    const { signal } = controller;
    void loadPages(signal).catch(err => {
      if (!signal.aborted) setError(message(err));
    });
    return () => controller.abort();
  }, [finishedRunId, loadPages, runId]);

  useEffect(() => {
    if (pageId === null) return;
    const controller = new AbortController();
    const signal = controller.signal;
    setPageError("");
    api<DocumentPage>(`${prefix}/pages/${pageId}`, { signal }).then(result => {
      if (!signal.aborted) setDocument(result);
    }).catch(err => { if (!signal.aborted) setPageError(message(err)); });
    return () => controller.abort();
  }, [pageId, prefix, run?.status]);

  async function start() {
    setStarting(true);
    setError("");
    try {
      setRun(await api<Crawl>(`${prefix}/crawls`, { method: "POST" }));
    } catch (err) {
      setError(message(err));
    } finally {
      setStarting(false);
    }
  }

  const labels = { queued: "Queued", running: "Crawling", completed: "Completed", failed: "Failed", interrupted: "Interrupted" };

  return (
    <div className="knowledge-workspace">
      <aside className="workspace-navigation">
        <nav className="section-rail" aria-label="Knowledge base sections">
          <a href="#overview">Overview</a>
          <a href="#extracted-pages">Extracted pages <span>{pages.length}</span></a>
          <a href="#ask-your-docs">Ask your docs</a>
          <a href="#responses">Responses</a>
        </nav>
        {history.recentResponses.length > 0 && <details className="workspace-questions" open>
          <summary>Saved questions</summary>
          <div className="workspace-list-scroll" role="region" aria-label="Saved question list" tabIndex={0}>
            <ul>{history.recentResponses.map(response => (
              <li key={response.id}>
                <a href={`#ask-question-${response.id}`}
                  aria-current={selectedQuestion === `#ask-question-${response.id}` ? "location" : undefined}
                  onClick={event => {
                    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
                    if (history.filter.trim() && !history.responses.some(answer => answer.id === response.id)) {
                      flushSync(() => history.changeFilter(""));
                    }
                  }}
                  onMouseEnter={event => showQuestionTooltip(event.currentTarget, response)}
                  onMouseLeave={hideQuestionTooltip}
                  onFocus={event => showQuestionTooltip(event.currentTarget, response)}
                  onBlur={hideQuestionTooltip}>
                  <span>{response.question}</span>
                </a>
              </li>
            ))}</ul>
          </div>
        </details>}
      </aside>
      {questionTooltip && history.recentResponses.some(response => response.id === questionTooltip.id) &&
        <div className="saved-question-tooltip" aria-hidden="true"
          style={{left: questionTooltip.left, top: questionTooltip.top, bottom: questionTooltip.bottom, maxHeight: questionTooltip.maxHeight}}
          onMouseEnter={() => window.clearTimeout(tooltipTimer.current)} onMouseLeave={hideQuestionTooltip}>
          {questionTooltip.title}
        </div>}
      <div className="workspace-body">
        <section id="overview" className="workspace-overview" aria-label="Overview">
          <EditableTitle base={base} onRename={onRename} />
          <p className="workspace-source">{base.source_url ?? "Atlas SDK sample docs"}</p>
          <div className="workspace-crawl">
            <div role="status">
              <h2>Crawl activity</h2>
              <p><strong>{run ? labels[run.status] : "Ready to crawl"}</strong>
                {run && <span className="crawl-count"> · {run.pages_saved} {run.pages_saved === 1 ? "page" : "pages"} saved</span>}</p>
              {run?.error && <p>{run.error}</p>}
            </div>
            <div className="action-group">
              <button className="danger quiet-button" onClick={onRemove} disabled={!ready || starting || active}>Remove</button>
              <button className="primary" onClick={start} disabled={!ready || starting || active}>
                {active || starting ? "Crawling…" : run ? "Run crawl again" : "Start crawl"}
              </button>
            </div>
          </div>
          {error && <div className="notice error" role="alert">{error}{" "}
            {!active && !starting && <button onClick={() => { setError(""); setRetryCount(count => count + 1); }}>Refresh</button>}
          </div>}
        </section>
        <section id="extracted-pages" className="workspace-pages" aria-labelledby="extracted-pages-title">
          <div className="pages-heading">
            <h2 id="extracted-pages-title">Extracted pages <span className="section-count">{pages.length}</span></h2>
            {pageId !== null && <Link className="clear-page" href={`${prefix}#extracted-pages`}><span aria-hidden="true">×</span> Clear selection</Link>}
          </div>
          {pages.length > 0 && <details className="page-picker" open={pageId === null}>
            <summary>Browse extracted pages</summary>
            <div className="workspace-list-scroll" role="region" aria-label="Extracted page list" tabIndex={0}>
              <ul>{pages.map(page => (
                <li key={page.id}><Link href={`${pageHref(base.id, page.id)}#extracted-pages`}
                  aria-current={pageId === page.id ? "page" : undefined} className="page-link">{page.title}</Link></li>
              ))}</ul>
            </div>
          </details>}
          {pageId === null ? (
            pages.length === 0 && <p>{active ? "Pages will appear when the crawl finishes." : "Run a crawl to extract pages."}</p>
          ) : visibleDocument ? (
            <article className="document reader-paper" aria-labelledby="reader-title">
              <header className="document-source">
                <h3 id="reader-title">{visibleDocument.title}</h3>
                <div className="reader-actions">
                  {base.source_url && <a className="inline-link" href={visibleDocument.url} target="_blank" rel="noreferrer">Open original page ↗</a>}
                  <button type="button" aria-controls="document-reader" aria-expanded={expanded}
                    onClick={() => setExpandedPageId(expanded ? null : pageId)}>
                    {expanded ? "Collapse reader" : "Expand reader"}
                  </button>
                </div>
                {headings.length > 0 && <details className="document-outline" key={visibleDocument.id}>
                  <summary>On this page</summary>
                  <ul>{headings.map(heading => (
                    <li key={heading.id} className={heading.level > firstHeadingLevel ? "outline-nested" : undefined}>
                      <a href={`#${heading.id}`} onClick={event => {
                        const outlineMenu = event.currentTarget.closest("details");
                        if (outlineMenu) outlineMenu.open = false;
                      }}>{heading.title}</a>
                    </li>
                  ))}</ul>
                </details>}
              </header>
              <div key={pageId} id="document-reader" ref={reader} className={expanded ? "reading-scroll reader-expanded" : "reading-scroll"}
                tabIndex={0} role="region" aria-label="Extracted document">
                <Markdown remarkPlugins={[remarkGfm]} components={readerComponents}>{visibleDocument.markdown}</Markdown>
              </div>
            </article>
          ) : <p role={pageError ? "alert" : "status"}>{pageError || "Loading page…"}</p>}
        </section>
        <AskDocs key={base.id} knowledgeBaseId={base.id} pageId={pageId} hasPages={pages.length > 0} history={history} />
      </div>
    </div>
  );
}
