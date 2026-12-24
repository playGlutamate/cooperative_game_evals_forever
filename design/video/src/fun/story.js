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
  const { runs, aloud, judge, improvement, landed, again } = STORY;
  const played = [...runs, ...(again.placeholder ? [] : [again.after])];
  const records = Object.fromEntries(await Promise.all(played.map(async ({ id }) =>
    [id, (await text(`${id}/transcript.jsonl`)).trim().split("\n").map((line) => JSON.parse(line))])));
  const spoken = (id) => records[id].filter((line) => ["reflection", "thinking", "said", "feel"].includes(line.type))
    .map((line) => line.text ?? line.note ?? "").join("\n");
  for (const { id, model } of played) must(records[id].some((line) => line.type === "player" && line.agent === model), `${id} was played by ${model}`);
  for (const { id, made } of runs) {
    const crafted = records[id].some((line) => line.events?.some((event) => event.startsWith("You crafted stone pick")));
    must(crafted === made, `${id} ${made ? "got" : "did not get"} the stone pick`);
  }
  for (const { run, quote } of aloud) check(quote, spoken(run));

  const { moments } = await json(`${judge.run}/taste.json`);
  for (const one of judge.lights) {
    const found = moments[one.moment];
    must(found.emotion === one.emotion && found.action === one.action, `${one.emotion} at action ${one.action}`);
  }
  must(judge.actions === Math.max(...records[judge.run].map((line) => line.step ?? 0)), "the length of the session");
  if (!improvement.placeholder) await proposed(improvement);
  if (!landed.placeholder) await merged(landed);
  if (!again.placeholder) for (const fact of again.facts) await counted(fact);
  return STORY;
}

async function proposed({ run, index, title, short, files }) {
  const proposal = (await json(`${run}/improvements.json`)).improvements[index];
  must(proposal.title === title, title);
  // A shorter wording may only leave words out.
  if (short) check(short, `${proposal.title}\n${proposal.change}\n${proposal.problem}`);
  for (const file of files) must(proposal.files.some((path) => path.endsWith(file)), file);
}

async function merged({ lines, number, title }) {
  const patch = (await text("landed.diff")).split("\n");
  // A line that ends in " …" is the start of one.
  const same = (real, shown) => (shown.endsWith(" …") ? real.startsWith(shown.slice(0, -2)) : real === shown);
  for (const { sign, line } of lines) must(patch.some((one) => one[0] === sign && same(one.slice(1).trim(), line)), line);
  const pull = await json("pull.json");
  must(pull.number === number && Boolean(pull.mergedAt) && pull.title === title, `pull request ${number}`);
}

/** A number on screen, counted again in the records: `path` leads to it in `file`. */
async function counted({ file, path, value }) {
  const found = path.split(".").reduce((at, key) => at?.[key], await json(file));
  must(String(found) === String(value), `${file} ${path} is ${value}`);
}
