"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api } from "./api-client";
import { baseHref, pageHref } from "./routes";

type AnswerSource = { id: number; title: string; url: string; excerpt: string };
type SavedAnswer = {
  id: number;
  question: string;
  created_at: string;
  status: "answered" | "excerpts" | "insufficient_evidence";
  answer: string | null;
  sources: AnswerSource[];
};

const titleQuestion = "What is the page title?";

function mergeAnswers(current: SavedAnswer[], incoming: SavedAnswer[]) {
  const byId = new Map(current.map(answer => [answer.id, answer]));
  for (const answer of incoming) byId.set(answer.id, answer);
  return Array.from(byId.values()).sort((a, b) => b.id - a.id).slice(0, 50);
}

export function useResponseHistory(knowledgeBaseId: number) {
  const [filter, setFilter] = useState("");
  const [recentResponses, setRecentResponses] = useState<SavedAnswer[]>([]);
  const [filteredResponses, setFilteredResponses] = useState<SavedAnswer[] | null>(null);
  const [recentLoading, setRecentLoading] = useState(true);
  const [recentError, setRecentError] = useState("");
  const [recentAttempt, setRecentAttempt] = useState(0);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [searchAttempt, setSearchAttempt] = useState(0);
  const activeSearch = useRef<AbortController | null>(null);
  const query = filter.trim();
  const path = `${baseHref(knowledgeBaseId)}/answers`;

  useEffect(() => {
    const request = new AbortController();
    api<SavedAnswer[]>(path, { signal: request.signal })
      .then(answers => {
        if (!request.signal.aborted) setRecentResponses(current => mergeAnswers(current, answers));
      })
      .catch(err => {
        if (!request.signal.aborted) setRecentError(err instanceof Error ? err.message : "DocWeft could not load saved responses.");
      })
      .finally(() => {
        if (!request.signal.aborted) setRecentLoading(false);
      });
    return () => request.abort();
  }, [path, recentAttempt]);

  useEffect(() => {
    if (!query) return;
    const request = new AbortController();
    activeSearch.current = request;
    const search = new URLSearchParams({ q: query });
    const timer = window.setTimeout(() => {
      api<SavedAnswer[]>(`${path}?${search}`, { signal: request.signal })
        .then(answers => {
          if (!request.signal.aborted) setFilteredResponses(answers);
        })
        .catch(err => {
          if (!request.signal.aborted) setSearchError(err instanceof Error ? err.message : "DocWeft could not search saved responses.");
        })
        .finally(() => {
          if (!request.signal.aborted) setSearchLoading(false);
        });
    }, 350);
    return () => { window.clearTimeout(timer); request.abort(); };
  }, [path, query, searchAttempt]);

  function retryHistory() {
    if (query) {
      activeSearch.current?.abort();
      setSearchError("");
      setSearchLoading(true);
      setSearchAttempt(attempt => attempt + 1);
    } else {
      setRecentError("");
      setRecentLoading(true);
      setRecentAttempt(attempt => attempt + 1);
    }
  }

  function changeFilter(value: string) {
    setFilter(value);
    if (value.trim() !== query) {
      activeSearch.current?.abort();
      setSearchLoading(Boolean(value.trim()));
      setSearchError("");
      if (!value.trim()) setFilteredResponses(null);
    }
  }

  function addResponse(answer: SavedAnswer) {
    setRecentResponses(current => mergeAnswers(current, [answer]));
    changeFilter("");
  }

  return {
    filter,
    recentResponses,
    responses: query ? (filteredResponses ?? recentResponses) : recentResponses,
    historyLoading: query ? searchLoading : recentLoading,
    historyError: query ? searchError : recentError,
    retryHistory,
    changeFilter,
    addResponse,
  };
}

export function AskDocs({ knowledgeBaseId, pageId = null, hasPages, history }: {
  knowledgeBaseId: number;
  pageId?: number | null;
  hasPages: boolean;
  history: ReturnType<typeof useResponseHistory>;
}) {
  const { filter, responses, historyLoading, historyError, retryHistory, changeFilter, addResponse } = history;
  const activeRequest = useRef<AbortController | null>(null);
  const [question, setQuestion] = useState("");
  const [newResponseId, setNewResponseId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => () => activeRequest.current?.abort(), []);

  useEffect(() => {
    if (newResponseId === null) return;
    const heading = document.getElementById(`ask-question-${newResponseId}`);
    if (heading) {
      heading.focus();
      setNewResponseId(null);
    }
  }, [newResponseId, responses]);

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = question.trim();
    if (!cleaned || !hasPages || activeRequest.current) return;
    const request = new AbortController();
    activeRequest.current = request;
    setError("");
    setBusy(true);
    try {
      const answer = await api<SavedAnswer>(`${baseHref(knowledgeBaseId)}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: cleaned, page_id: pageId }),
        signal: request.signal,
      });
      if (!request.signal.aborted) {
        setQuestion("");
        addResponse(answer);
        setNewResponseId(answer.id);
      }
    } catch (err) {
      if (!request.signal.aborted) {
        setError(err instanceof Error ? err.message : "DocWeft could not answer this question.");
      }
    } finally {
      if (!request.signal.aborted) {
        activeRequest.current = null;
        setBusy(false);
      }
    }
  }

  return (
    <section id="ask-your-docs" aria-labelledby="ask-docs-title" className="ask-docs">
      <div className="panel">
        <h2 id="ask-docs-title">Ask your docs</h2>
        <p>{hasPages ? "Ask a question about the pages in this knowledge base." : "Crawl this knowledge base to ask about its pages."}</p>
        <form className="ask-form" onSubmit={ask}>
          <label htmlFor="docs-question">Your question</label>
          <textarea id="docs-question" name="question" rows={2} maxLength={1000} value={question}
            onChange={event => setQuestion(event.target.value)} disabled={!hasPages || busy}
            placeholder="How do I get started?" required />
          <button className="primary" type="submit" disabled={!hasPages || busy || !question.trim()}>
            {busy ? "Asking…" : "Ask"}
          </button>
        </form>
        {hasPages && pageId !== null && (
          <button type="button" className="ask-suggestion" onClick={() => {
            setQuestion(titleQuestion);
            document.getElementById("docs-question")?.focus();
          }} disabled={busy}>{titleQuestion}</button>
        )}
        {busy && <p className="ask-result" role="status">Looking for supporting passages…</p>}
        {error && <p className="error-text" role="alert">{error}</p>}
      </div>
      <section id="responses" className="ask-responses" aria-labelledby="ask-responses-title">
        <h2 id="ask-responses-title">Responses</h2>
        <div className="response-search">
          <label htmlFor="question-filter">Search past questions</label>
          <div className="response-search-controls">
            <input id="question-filter" type="search" value={filter} maxLength={200}
              placeholder="Enter keywords" onChange={event => changeFilter(event.target.value)} />
            {filter && <button type="button" onClick={() => {
              changeFilter("");
              document.getElementById("question-filter")?.focus();
            }}>Clear</button>}
          </div>
        </div>
        {historyLoading && responses.length === 0 && <p role="status">Loading saved responses…</p>}
        {historyError && (
          <div className="notice error">
            <p role="alert">{historyError}</p>
            <button type="button" className="ask-suggestion" onClick={retryHistory}>Retry</button>
          </div>
        )}
        {!responses.length && !historyLoading && !historyError && <p role="status">{filter.trim() ? "No questions match those keywords." : "No responses yet."}</p>}
        <div className="ask-response-list" aria-busy={historyLoading}>
          {responses.map(response => (
            <SavedResponse key={response.id} knowledgeBaseId={knowledgeBaseId} response={response} />
          ))}
        </div>
      </section>
    </section>
  );
}

function SavedResponse({ knowledgeBaseId, response }: {
  knowledgeBaseId: number;
  response: SavedAnswer;
}) {
  const questionId = `ask-question-${response.id}`;
  const sourcePrefix = `ask-source-${response.id}-`;
  return (
    <article className="response-card" aria-labelledby={questionId}>
      <div className="panel">
        <h3 id={questionId} className="ask-submitted" tabIndex={-1}>{response.question}</h3>
        <div className="ask-result">
          {response.status === "answered" ? <p className="ask-answer">{response.answer}</p>
            : response.status === "excerpts" ? <p>Matching passages are available. Configure Gemini on the backend to generate an answer.</p>
              : <p>I couldn’t find enough evidence in this knowledge base to answer that.</p>}

        </div>
      </div>
      {response.sources.length > 0 && (
        <div className="ask-evidence">
          {response.sources.map((source, index) => (
            <details key={source.id} id={`${sourcePrefix}${source.id}`}>
              <summary>Source {index + 1} · {source.title}</summary>
              <blockquote>{source.excerpt}</blockquote>
              <Link href={`${pageHref(knowledgeBaseId, source.id)}#extracted-pages`} className="inline-link">
                Read extracted page
              </Link>
            </details>
          ))}
        </div>
      )}
    </article>
  );
}
