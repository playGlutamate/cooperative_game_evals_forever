// The parts of the real runs that the film shows. story.js checks each against the records. A part with `placeholder` is
// made up to try the layout, and the scene that shows it carries a mark.
export const STORY = {
  goal: "Craft a stone pick",
  runs: [
    ...[1, 2, 3, 4, 5].map((n) => ({ id: `haiku_${n}`, model: "claude-haiku-5-5", shot: `crew_${n}`, made: ![2, 3].includes(n) })),
    { id: "opus_1", model: "claude-opus-5-6", shot: "crew_6", made: true },
  ],
  lead: { run: "haiku_1", shot: "play_lead" },
  aloud: [
    { run: "opus_1", shot: "aloud_1", quote: "That looks pretty: warm trees, an island, and the tiny sapling right beside me.", good: true },
    { run: "opus_1", shot: "aloud_2", quote: "It looked like cobblestone, but it was \"blight\" and dropped dirt. That fooled me.", good: false },
  ],
  judge: {
    run: "opus_1", actions: 15,
    lights: [[0, "curiosity", 0], [6, "impressed", 6], [7, "surprise", 8], [10, "confusion", 10], [12, "tension", 12], [15, "satisfaction", 15]]
      .map(([moment, emotion, action], i) => ({ moment, emotion, action, shot: `light_${i}` })),
  },
  improvement: {
    run: "opus_1", index: 0, title: "Paint blight as sick soil, not as grey cobblestone", files: ["web/src/art.js"], shot: "improve",
  },
  landed: {
    placeholder: true, // Until the pull request is merged.
    file: "web/src/art.js", number: 157, title: "Deeproot: paint blight as sick soil, not as grey cobblestone",
    lines: [
      ["-", "blight: (x, y) => { const c = cobbles(x, y, …"],
      ["+", "// Sick soil: plum-brown, with thin veins of rot. It must not look like stone."],
      ["+", "blight: veins(ramps(\"#33222f\", \"#47303c\", …"],
    ].map(([sign, line]) => ({ sign, line })),
  },
  again: {
    before: { id: "opus_1", model: "claude-opus-5-6", shot: "before", quote: "It looked like cobblestone" },
    after: { id: "opus_after", model: "claude-opus-5-6", shot: "after", quote: "a pink-veined sick ground" },
    runs: [...[1, 2, 3, 4, 5].map((n) => ({ id: `haiku_after_${n}`, model: "claude-haiku-5-5" })), { id: "opus_after", model: "claude-opus-5-6" }],
    made: [4, 6], // How many got the stone pick, before and after.
    title: ["The agents *play again*"],
  },
};
