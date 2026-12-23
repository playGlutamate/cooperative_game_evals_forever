// The timing of the Dendrology Battle trailer. Music reads the same numbers through `node src/dendrology/timeline.js`.
import { plan, print } from "../timeline.js";

export const DENDROLOGY = plan([
  ["intro", 2.5],
  ["blind", 2.5],
  ["eyes", 3],
  ["sound", 2.5],
  ["screen", 1.5],
  ["sprites", 1.5],
  ["duel", 3.5],
  ["change", 2.5],
  ["outro", 3],
]);

print(import.meta.url, DENDROLOGY);
