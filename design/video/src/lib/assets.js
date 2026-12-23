import { drawState, loadSprites } from "/playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/web/render.js";

const LEVEL = "/playtest_environments/pl/playglutamate/carrot_count_sheep_level_1";
const RUNS = {
  "play_visual/opus": "play_visual/rollouts/claude-opus-5-6/20261223T055730Z-play_visual-claude-opus-5-6",
  "multi_view/opus": "multi_view/rollouts/claude-opus-5-6/20261223T060405Z-multi_view-claude-opus-5-6",
  "multi_agent_4p/opus": "multi_agent_4p/rollouts/claude-opus-5-6/20261223T060155Z-multi_agent_4p-claude-opus-5-6",
  "multi_agent_4p/haiku": "multi_agent_4p/rollouts/claude-haiku-5-5/20261223T060155Z-multi_agent_4p-claude-haiku-5-5",
  "add_hole_mechanic/opus": "add_hole_mechanic/rollouts/claude-opus-5-6/20261223T060843Z-add_hole_mechanic-claude-opus-5-6",
};

export async function image(url) {
  const picture = new Image();
  picture.src = url;
  await picture.decode();
  return picture;
}

/** The real recorded run: `{ initial_state, steps: [{ action, message, state }], outcome }`. */
export async function replay(name) {
  const response = await fetch(`${LEVEL}/derived_tasks/${RUNS[name]}/replay.json`);
  if (!response.ok) throw new Error(`no replay for ${name}`);
  return response.json();
}

export async function loadEnv() {
  const sprites = await loadSprites(`${LEVEL}/environment/assets/`);
  return { LEVEL, sprites, drawState, image, replay };
}
