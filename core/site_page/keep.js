// The two large files of Python, kept in the browser's own storage. Its ordinary cache may drop files of this size.
const PREFIX = "cgef-python-";

export const about = fetch(new URL("sizes.json", import.meta.url)).then((response) => response.json());

/** Like `fetch`, but only the first time. Without storage, as in some private windows, it is just `fetch`. */
export async function keep(address, network) {
  const { version } = await about;
  const store = await self.caches?.open(PREFIX + version).catch(() => undefined);
  const kept = await store?.match(address).catch(() => undefined);
  if (kept) return kept;
  const response = await network(address);
  if (store && response.ok) {
    store.put(address, response.clone()).catch(() => {});
    for (const name of await caches.keys()) {
      if (name.startsWith(PREFIX) && name !== PREFIX + version) caches.delete(name);
    }
  }
  return response;
}
