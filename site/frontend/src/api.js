export async function api(path, body) {
  const t = performance.now();
  const res = await fetch(path, body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : undefined);
  if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
  const data = await res.json();
  return { data, ms: Number(res.headers.get("X-Compute-Ms")), total: performance.now() - t };
}
export const fmt = (x) => Math.round(x).toLocaleString("ru-RU").replace(/,/g, " ");
