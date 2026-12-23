// `game_view` of view.py: what the screen shows, as data. test_browser.py compares the two on whole battles.
const MOVES = {
  2: ["Scrape", 0], 7: ["Pine Needle", 1], 8: ["Pinecone", 2], 9: ["Pine Sap", 1],
  16: ["Fan Leaf", 1], 17: ["Stinky Seed", 1], 18: ["Gold Leaves", 3],
};
const MENUS = { 2: "commands", 3: "moves" };
const COMMANDS = ["MOVE", "POT", "SWAP", "FLEE", "ROOT"];
const INTENTS = { 1: "HIT", 2: "BIG HIT", 3: "ROOT", 4: "TRICK" };
const NAMES = { 3: "Eastern white pine", 4: "Ginkgo" };
const PINE = 0;
const GINKGO = 1;
const PARTY = [0x20, 0x90];
const LOSS = [0x102, 0x100];

const u16 = (data, at) => data[at] | (data[at + 1] << 8);
export const isOver = (block) => block[0x06] === 2;

function tree(block, side) {
  const at = PARTY[side];
  const [might, guard, pace] = new Int8Array(block.slice(0x14 + 3 * side, 0x17 + 3 * side).buffer);
  return {
    name: NAMES[block[at]] ?? "?",
    level: block[at + 1],
    vigor: u16(block, at + 2),
    max_vigor: u16(block, at + 4),
    sap: block[0x1c + side],
    max_sap: 5,
    status: [null, "blight", "dormant"][block[at + 16] & 7] ?? null,
    stages: { might, guard, pace },
    projected_loss: u16(block, LOSS[side]),
  };
}

function pineMoves(block) {
  const numbers = [...block.slice(PARTY[PINE] + 8, PARTY[PINE] + 12)].filter(Boolean);
  return numbers.map((number, index) => {
    const [name, sap] = MOVES[number] ?? ["?", 0];
    return { slot: index + 1, name, sap_cost: sap, enough_sap: sap <= block[0x1c] };
  });
}

export function gameView(block) {
  const menu = MENUS[block[0x0c]];
  const moves = pineMoves(block);
  const cursor = block[0x0d];
  const intent = menu && INTENTS[block[0x1e]];
  const view = {
    status: !isOver(block) ? "playing" : block[0x07] === 0 ? "won" : "lost",
    turn: block[0x0f],
    pine: { ...tree(block, PINE), root_ready: block[0x104] === 0 },
    ginkgo: tree(block, GINKGO),
    menu: menu ? { name: menu, cursor: menu === "commands" ? (COMMANDS[cursor] ?? "?") : moves[cursor].name } : null,
    moves,
  };
  if (!block[0x05]) view.ginkgo.announces = intent ? { kind: intent, move: MOVES[block[0x1f]]?.[0] ?? null } : null;
  return view;
}
