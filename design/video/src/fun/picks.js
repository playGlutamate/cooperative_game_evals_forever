// The parts of the real runs that the film shows. story.js checks each against the records. While `placeholder` is true, all of it is
// made up to try the layout, and every scene that shows it carries a mark.
export const STORY = {
  placeholder: true,
  goal: "Craft a stone pick",
  runs: [1, 2, 3, 4, 5, 6].map((n) => ({ id: `run${n}`, model: n === 6 ? "claude-opus-5-6" : "claude-haiku-5-5", shot: `crew_${n}` })),
  lead: { run: "run1", shot: "play_lead", from: 12 },
  aloud: [
    { run: "run1", shot: "aloud_1", quote: "Words that a player really said will stand here, about this long", good: true },
    { run: "run6", shot: "aloud_2", quote: "And here another player says what it did not understand at all", good: false },
  ],
  judge: {
    run: "run1", moments: 9, actions: 60,
    lights: [["curiosity", 4], ["confusion", 11], ["frustration", 19], ["surprise", 33], ["satisfaction", 44], ["joy", 57]]
      .map(([emotion, action], i) => ({ emotion, action, moment: i, shot: `light_${i}` })),
  },
  improvement: { run: "run1", index: 0, title: "One concrete change to the game stands here", files: ["web/src/hints.js", "web/src/live.js"], shot: "improve" },
  landed: {
    file: "web/src/hints.js", number: 0, title: "The title of the pull request",
    lines: [[" ", "const line = \"as it was\";"], ["-", "const old = \"taken out\";"], ["+", "const fresh = \"put in\";"], ["+", "show(fresh);"], [" ", "return line;"]].map(([sign, line]) => ({ sign, line })),
  },
  again: {
    before: { shot: "before", words: "What it was" }, after: { id: "run7", model: "claude-haiku-5-5", shot: "after", words: "What it is" },
    title: ["The players *play again*"], facts: [],
  },
};
