import assert from "node:assert/strict";
import { test } from "node:test";
import { pollCrawl } from "../app/crawl-polling.ts";

const running = { status: "running", pages_saved: 1 };
const tick = async (timers, milliseconds) => {
  timers.tick(milliseconds);
  await Promise.resolve();
};

test("slows unchanged progress, resets on progress, and stops at completion", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const statuses = [running, running, running, { ...running, pages_saved: 2 }, { status: "completed", pages_saved: 2 }];
  const updates = [];
  let requests = 0;
  const stop = pollCrawl(
    running,
    async () => statuses[requests++],
    status => updates.push(status),
    assert.fail,
  );
  t.after(stop);

  await tick(t.mock.timers, 1999);
  assert.equal(requests, 0);
  await tick(t.mock.timers, 1);
  assert.equal(requests, 1);
  await tick(t.mock.timers, 3999);
  assert.equal(requests, 1);
  await tick(t.mock.timers, 1);
  assert.equal(requests, 2);
  await tick(t.mock.timers, 8000);
  assert.equal(requests, 3);
  await tick(t.mock.timers, 7999);
  assert.equal(requests, 3);
  await tick(t.mock.timers, 1);
  assert.equal(requests, 4);
  await tick(t.mock.timers, 2000);
  assert.equal(requests, 5);
  await tick(t.mock.timers, 60_000);
  assert.equal(requests, 5);
  assert.deepEqual(updates, statuses);
});

test("cancels an active request without overlapping another or publishing stale status", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let requests = 0;
  let signal;
  let resolve;
  const stop = pollCrawl(
    running,
    requestSignal => {
      requests++;
      signal = requestSignal;
      return new Promise(complete => { resolve = complete; });
    },
    () => assert.fail("aborted status was published"),
    assert.fail,
  );
  t.after(stop);
  await tick(t.mock.timers, 2000);
  await tick(t.mock.timers, 60_000);
  assert.equal(requests, 1);
  stop();
  resolve(running);
  await tick(t.mock.timers, 60_000);
  assert.equal(requests, 1);
  assert.equal(signal.aborted, true);
});

test("backs off when a request fails and recovers when the API responds", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const offline = new Error("API unavailable");
  const updates = [];
  const errors = [];
  let requests = 0;
  const stop = pollCrawl(
    running,
    async () => {
      if (++requests === 1) throw offline;
      return { status: "failed", pages_saved: 0 };
    },
    status => updates.push(status),
    error => errors.push(error),
  );
  t.after(stop);

  await tick(t.mock.timers, 2000);
  assert.deepEqual(errors, [offline]);
  await tick(t.mock.timers, 3999);
  assert.equal(requests, 1);
  await tick(t.mock.timers, 1);
  assert.equal(requests, 2);
  assert.equal(updates[0].status, "failed");
  await tick(t.mock.timers, 60_000);
  assert.equal(requests, 2);
});
