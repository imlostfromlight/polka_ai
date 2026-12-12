import * as E from "./engine.js";

// Same shape as the server API, but computed in the browser.
export async function api(path, body) {
  await E.load();
  const t = performance.now();
  const url = new URL(path, "http://x");
  const parts = url.pathname.split("/").filter(Boolean);
  let data;
  if (parts[1] === "meta") data = E.meta();
  else if (parts[1] === "shops") data = E.allShops();
  else if (parts[1] === "shop") data = E.shop(decodeURIComponent(parts[2]));
  else if (parts[1] === "recommend") data = E.recommend(body);
  else if (parts[1] === "districts") data = E.districts(url.searchParams.get("sku_id"));
  else if (parts[1] === "rep") data = E.rep(parts[2]);
  const ms = performance.now() - t;
  return { data, ms, total: ms };
}
export const load = E.load;
export const fmt = (x) => Math.round(x).toLocaleString("ru-RU").replace(/,/g, " ");
