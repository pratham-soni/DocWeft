import type { Crawl } from "./api-client";

const initialDelay = 2000;
const maximumDelay = 8000;

export function isActiveCrawl(run: Crawl | null) {
  return run?.status === "queued" || run?.status === "running";
}

export function pollCrawl(
  initial: Crawl,
  getStatus: (signal: AbortSignal) => Promise<Crawl>,
  onStatus: (status: Crawl) => void,
  onError: (error: unknown) => void,
) {
  const controller = new AbortController();
  const { signal } = controller;
  let previous = initial;
  let delay = initialDelay;
  let timer = setTimeout(poll, delay);

  function scheduleNext(progressed: boolean) {
    delay = progressed ? initialDelay : Math.min(delay * 2, maximumDelay);
    timer = setTimeout(poll, delay);
  }

  async function poll() {
    let status: Crawl;
    try {
      status = await getStatus(signal);
    } catch (error) {
      if (!signal.aborted) {
        onError(error);
        scheduleNext(false);
      }
      return;
    }
    if (signal.aborted) return;

    onStatus(status);
    if (isActiveCrawl(status)) {
      const progressed = previous.status !== status.status || previous.pages_saved !== status.pages_saved;
      previous = status;
      scheduleNext(progressed);
    }
  }

  return () => {
    clearTimeout(timer);
    controller.abort();
  };
}
