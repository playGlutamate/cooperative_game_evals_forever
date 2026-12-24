// What a page can say about itself, if it wants to. The picture shows the rest. In the game's own code:
//
//   window.playtester?.connect({
//     name: "Starfall",
//     about: "Catch ten stars before three fall down.",
//     observe: () => ({ text: `Score ${score}`, status: score >= 10 ? "won" : "playing" }),   // or just a text
//     state: () => ({ stars }),                                                               // for the report only
//     actions: [
//       { name: "jump", description: "Jump up", press: ["space"], seconds: 0.3 },
//       { name: "buy", description: "Buy an item", arguments: { ...JSON Schema... }, do: ({ item }) => shop.buy(item) },
//     ],
//     controls: false,   // only these actions, no raw keys and mouse
//   });
//
// Without playtester there is no `window.playtester`, and the line does nothing.
(() => {
  "use strict";
  const said = {};
  let connected = false;
  let acting = false;
  let acted = null; // how the last action ended, or null while it goes on
  const newTask = () =>
    new Promise((go) => {
      const channel = new MessageChannel();
      channel.port1.onmessage = () => (channel.port1.close(), go());
      channel.port2.postMessage(0);
    });
  class Refused extends Error {}
  const problem = (error) => String(error?.stack ?? error);
  const own = () => said.actions ?? [];

  Object.defineProperty(window, "playtester", {
    value: { connect: (more = {}) => void (Object.assign(said, more), (connected = true)), Refused },
  });
  Object.defineProperty(window, Symbol.for("playtester.words"), {
    value: {
      about: () =>
        connected
          ? {
              name: String(said.name ?? ""),
              about: String(said.about ?? ""),
              controls: said.controls !== false,
              actions: own().map(({ name, description = "", arguments: takes, press, seconds }) => ({
                name, description, press, seconds,
                arguments: takes ?? { type: "object", properties: {} },
              })),
            }
          : null,
      look: async () => {
        if (!connected) return null;
        const seen = {};
        try {
          const answer = await said.observe?.();
          Object.assign(seen, typeof answer === "object" ? answer : { text: String(answer ?? "") });
        } catch (error) {
          seen.problems = [problem(error)];
        }
        try {
          if (said.state) seen.state = await said.state();
        } catch (error) {
          seen.problems = [...(seen.problems ?? []), problem(error)];
        }
        // what cannot be sent, such as a scene that holds itself, is left out and named
        for (const [key, value] of Object.entries(seen)) {
          try {
            seen[key] = value === undefined ? null : JSON.parse(JSON.stringify(value));
          } catch (error) {
            delete seen[key];
            seen.problems = [...(seen.problems ?? []), `playtester: ${key} cannot be sent: ${error.message}`];
          }
        }
        return seen;
      },
      act: async (name, given) => {
        if (!connected) return null; // a page within the page, or around it
        const action = own().find((one) => one.name === name);
        if (typeof action?.do !== "function") return { problem: `the action ${name} has neither \`press\` nor \`do\`` };
        const doing = (async () => {
          try {
            await action.do(given);
            return {};
          } catch (error) {
            return error instanceof Refused ? { refused: error.message } : { problem: problem(error) };
          }
        })();
        acting = true;
        acted = null;
        doing.then((answer) => (acted = answer));
        // The clock stands still now. An action that waits for it, such as one with a timer, goes on when time does.
        for (let turn = 0; turn < 5 && !acted; turn++) await newTask();
        return acted ?? { pending: "yes" };
      },
      acted: () => (acting ? (acted ?? { pending: "yes" }) : null),
    },
  });
})();
