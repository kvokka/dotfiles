// That an answer of the owner reaches a coder of the same run (review-loop.mjs), what a session of it is shown of the
// history, and the refusal of a brief too large (persist.mjs), without T3: `node lib/review-loop.test.mjs`.
import assert from "node:assert/strict";
import { records } from "./test-runtime.mjs";

const briefs = {}; // name of a session -> its brief
const owner = [{ value: { choice: "answer", reason: "paint it blue" } }, null]; // the second question is withdrawn
const blocked = { status: "blocked", question: "Which colour?", report: "", observations: [] };
const sessions = {
  "coder-1": blocked,
  "coder-2": blocked,
  "coder-3": { status: "done", report: "", observations: [] },
  "reviewer-3": { score: 5, findings: [{ weight: "blocking", text: "a bug" }], review: "", observations: [] },
  summary: "the summary",
};
const steps = {
  setup: { value: { base: "b", branch: "main", worktree: "/repo" } },
  budgets: { value: { ci: 300, test: 20 } },
  "ci-3": { code: 0, seconds: 1, head: "h", dirty: 0, stable: true, log: "ci.log", excerpt: "", previous: [] },
  "tree-3": { head: "h", dirty: 0 },
  "end-tree": { head: "h", dirty: 0 },
};
const { step } = T3;
T3.step = (name, options, body) => (name in steps ? Effect.succeed(steps[name]) : step(name, options, body));
T3.ask = () => Effect.sync(() => owner.shift());
T3.stop = (reason) => Effect.succeed(reason);
T3.agent = { try: (name, { brief }) => Effect.sync(() => {
  assert.ok(name in sessions, `no session ${name} was expected`);
  briefs[name] = brief;
  return { outcome: "done", value: sessions[name] };
}) };
const loop = (await import("../review-loop.mjs")).default;

// An answer counts as a round; one in the last round, given or withdrawn, is followed by one round more.
const ended = await loop.body({ project: "/repo", task: "paint it", ci: "true", rounds: 2 }, { id: "loop-test" }).run();
assert.deepEqual(Object.keys(briefs), ["coder-1", "coder-2", "coder-3", "reviewer-3", "summary"]);
assert.match(briefs["coder-2"], /round 2 of 2.*paint it blue/s);
assert.match(briefs["coder-3"], /round 3 of 3.*paint it blue.*the owner left it unanswered: decide it yourself/s);
assert.match(ended, /^not passed by round 3/);

// Invalid model results are corrected before a gate or an owner question.
sessions["coder-1"] = { status: "blocked", question: "  ", report: "", observations: [] };
sessions["coder-1-correct-1"] = { status: "done", report: "", observations: [] };
sessions["reviewer-1"] = { score: 2, findings: [], review: "", observations: [] };
sessions["reviewer-1-correct-1"] = { score: 9, findings: [], review: "", observations: [] };
steps["ci-1"] = steps["ci-3"];
steps["tree-1"] = steps["tree-3"];
let result = await loop.body({ project: "/repo", task: "paint", ci: "true", rounds: 1 }, { id: "correct" }).run();
assert.match(briefs["coder-1-correct-1"], /blocked requires a meaningful question/);
assert.match(briefs["reviewer-1-correct-1"], /score and blocking findings contradict/);
assert.match(result.outcome, /^passed/);
steps["end-tree"] = { head: "other", dirty: 0 };
result = await loop.body({ project: "/repo", task: "paint", ci: "true", rounds: 1 }, { id: "moved" }).run();
assert.match(result.outcome, /^not passed: the tree changed/);
assert.equal(result.head, "h");
await assert.rejects(loop.body({ project: "/repo", task: "paint", rounds: 0 }, { id: "invalid" }).run(), /rounds a positive integer/);

// A stalled score leaves the decision to the owner only while another round is available.
steps["end-tree"] = steps["tree-3"];
for (let round = 1; round <= 4; round++) {
  sessions[`coder-${round}`] = sessions["coder-3"];
  sessions[`reviewer-${round}`] = sessions["reviewer-3"];
  steps[`ci-${round}`] = steps["ci-3"];
  steps[`tree-${round}`] = steps["tree-3"];
}
const questions = [];
T3.ask = (name) => Effect.sync(() => (questions.push(name), { value: { choice: "accept" } }));
const stalled = (rounds) => loop.body({ project: "/repo", task: "paint", ci: "true", rounds }, { id: `stall-${rounds}` }).run();
assert.match(await stalled(4), /^not passed by round 4/);
assert.deepEqual(questions, []);
assert.match((await stalled(5)).outcome, /^accepted by the owner/);
assert.deepEqual(questions, ["stall-4"]);

const { sinceReview } = await import("./review-loop-history.mjs");
const { tooLarge } = await import("./persist.mjs");

const history = [
  "### Round 1, coder: done\nr1",
  "### Round 1, review: 8/10, continue\nfix x",
  "### Round 2, coder: partial\nr2",
  "### Round 3, coder: done\nr3",
];
assert.equal(sinceReview(history), history.slice(1).join("\n\n"));
assert.equal(sinceReview(history.slice(0, 2)), history[1]);
assert.equal(sinceReview(history.slice(0, 1)), history[0]);
assert.equal(sinceReview([]), "(none yet)");

assert.ok(tooLarge("the agent could not be started: Could not start the thread: Message exceeds 120,000 characters after expanding quotes (it has 120,446). Shorten it and try again."));
assert.ok(!tooLarge("the agent timed out"));
assert.ok(!tooLarge(undefined));

// Reading the board does not acknowledge it until the coder returns a result.
records.set("epic/test/requests/client", [{ id: "api", to: "server", need: "endpoint", why: "client" }]);
records.set("epic/test/answers/server", [{ from: "client", id: "api", status: "refused", note: "first" }]);
T3.ask = () => Effect.succeed({ value: { choice: "stop" } });
T3.agent.try = (name) => Effect.sync(() => {
  if (name === "summary") return { outcome: "done", value: "summary" };
  assert.equal(name, "coder-1");
  assert.equal(records.has("epic/test/seen/client"), false);
  return { outcome: "done", value: { ...blocked, requests: [{ id: "api", to: "server", need: "endpoint", why: "client" }] } };
});
await loop.body({ project: "/repo", task: "paint it", ci: "true", rounds: 1, epic: { id: "test", repo: "client", rules: "" } }, { id: "loop-board" }).run();
const { board, unseen } = await import("./requests.mjs");
assert.equal(unseen(await board("test").run(), "client").length, 0);
