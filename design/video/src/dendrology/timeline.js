// The timing of the Dendrology Battle trailer. Music reads the same numbers through `node src/dendrology/timeline.js`.
import { plan, print } from "../timeline.js";

export const DENDROLOGY = plan([
  ["intro", 3.5],
  ["blind", 3],
  ["eyes", 3],
  ["sound", 3],
  ["screen", 2],
  ["sprites", 2],
  ["duel", 3.5],
  ["change", 3],
  ["outro", 2.5],
]);

print(import.meta.url, DENDROLOGY);
