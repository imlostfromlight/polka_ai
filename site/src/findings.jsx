// Numbers from the repo's own checks (python -m metrix report), exported to data.json by site/tools/export.py.
export const rows = (f) => (f?.table?.data ?? []).map((r) => Object.fromEntries(f.table.columns.map((c, i) => [c, r[i]])));
export const pct = (x) => `${Math.round(x)}%`;
export const num = (x, d = 1) => Number(x).toFixed(d).replace(".", ",");
// "41%" and "36.7" are inside the evidence text of big_formats: take them from there, not by hand
export function problem(F) {
  const e = F.big_formats?.evidence ?? "";
  const fail = e.match(/провалов было бы \d+% вместо (\d+)%/)?.[1];
  const frozen = e.match(/из ([\d.]+) млн ₸,/)?.[1];
  return { fail: fail ? Number(fail) : null, frozen: frozen ? Number(frozen) : null };
}
export function Bars({ items, max, unit = "", digits = 0, hi }) {
  const top = max ?? Math.max(...items.map((x) => x[1]));
  return (
    <div className="bars2">{items.map(([name, v], i) => (
      <div key={name} className={"br" + (hi?.(name, i) ? " ours" : "")} title={`${name}: ${num(v, digits)}${unit}`}>
        <span>{name}</span><div className="track"><i style={{ width: `${(v / top) * 100}%` }} /></div><b>{num(v, digits)}{unit}</b>
      </div>))}</div>
  );
}
