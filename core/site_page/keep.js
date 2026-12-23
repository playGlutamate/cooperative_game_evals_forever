// The two large files of Python, kept in the browser's own storage. Its ordinary cache may drop files of this size.
const PREFIX = "cgef-python-";

export const about = fetch(new URL("sizes.json", import.meta.url)).then((response) => response.json());

/** Like `network`, but only the first time. Without storage, as in some private windows, it is just that. */
export async function keep(address, network) {
  const { version, sizes } = await about;
  const store = await self.caches?.open(PREFIX + version).catch(() => undefined);
  const kept = await store?.match(address).catch(() => undefined);
  if (kept) return kept;
  const response = await network(address, { cache: "no-cache" }); // asks again if the browser holds an old answer
  if (store && response.ok) put(store, address, response.clone(), sizes).catch(() => {});
  return response;
}

/** Only a whole file: a proxy may answer with a page of its own, and that must not stay. */
async function put(store, address, response, sizes) {
  const body = await response.arrayBuffer();
  if (body.byteLength !== sizes[address.split("/").pop()]) return;
  await store.put(address, new Response(body, { headers: { "Content-Type": response.headers.get("Content-Type") } }));
  const { version } = await about;
  await forget(PREFIX + version);
}

/** Drops what is stored, but for `current`. */
export async function forget(current = "") {
  const names = (await self.caches?.keys().catch(() => [])) ?? [];
  await Promise.all(names.filter((name) => name.startsWith(PREFIX) && name !== current).map((name) => caches.delete(name)));
}
