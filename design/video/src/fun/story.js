// What the film says about the real runs. gather.py copies their records to out/fun/data/, and nothing here is believed:
// `load` compares every quote, name, number and line with those records, and the film does not start if one differs.
import { check } from "../dendrology/game.js";
import { STORY } from "./picks.js";

const DATA = "/design/video/out/fun/data";
const MODELS = { "claude-haiku-5-5": "Haiku 5.5", "claude-opus-5-6": "Opus 5.6" };
export const modelName = (id) => MODELS[id] ?? id;

const text = async (path) => {
  const response = await fetch(`${DATA}/${path}`);
  if (!response.ok) throw new Error(`${path} is missing. Run src/fun/gather.py first.`);
  return response.text();
};
const json = async (path) => JSON.parse(await text(path));
const must = (truth, what) => {
  if (!truth) throw new Error(`the film says something that the records do not: ${what}`);
};

let story;
/** The checked story. Every scene awaits this in its `load`. */
export const tell = () => (story ??= load());

async function load() {
  if (STORY.placeholder) return STORY;
  const { runs, aloud, judge, improvement, landed, again } = STORY;
  const records = Object.fromEntries(await Promise.all([...runs, again.after].map(async (run) => [run.id, {
    lines: (await text(`${run.id}/transcript.jsonl`)).trim().split("\n").map((line) => JSON.parse(line)),
  }])));
  const spoken = (id) => records[id].lines
    .filter((line) => ["reflection", "thinking", "said", "feel"].includes(line.type)).map((line) => line.text ?? line.note ?? "").join("\n");
  for (const run of [...runs, again.after]) must(records[run.id].lines.some((line) => line.type === "player" && line.agent === run.model), `${run.id} was played by ${run.model}`);
  for (const { run, quote } of aloud) check(quote, spoken(run));

  const taste = await json(`${judge.run}/taste.json`);
  must(taste.moments.length === judge.moments, `${judge.moments} moments`);
  for (const one of judge.lights) {
    const found = taste.moments[one.moment];
    must(found.emotion === one.emotion && found.action === one.action, `${one.emotion} at action ${one.action}`);
  }
  must(judge.actions >= Math.max(...judge.lights.map((one) => one.action)), "the length of the session");
  const { improvements } = await json(`${improvement.run}/improvements.json`);
  const proposal = improvements[improvement.index];
  must(proposal.title === improvement.title, improvement.title);
  for (const file of improvement.files) must(proposal.files.some((path) => path.endsWith(file)), file);
  const patch = await text("landed.diff");
  for (const { sign, line } of landed.lines) must(patch.split("\n").includes(`${sign}${line}`), line);
  const pull = await json("pull.json");
  must(pull.number === landed.number && Boolean(pull.merged_at ?? pull.mergedAt) && pull.title === landed.title, `pull request ${landed.number}`);
  for (const { file, path, value } of again.facts) {
    const found = path.split(".").reduce((at, key) => at?.[key], await json(file));
    must(String(found) === String(value), `${file} ${path} is ${value}`);
  }
  return STORY;
}
