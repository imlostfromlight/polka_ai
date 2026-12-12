import { fmt } from "./api.js";

// No coordinates in the data: districts are drawn as a schematic grid, not a real map.
export default function DistrictGrid({ rows, selected, onPick, measure = "potential" }) {
  if (!rows?.length) return null;
  const values = rows.map((r) => r[measure] ?? 0);
  const lo = Math.min(...values), hi = Math.max(...values);
  const shade = (v) => {
    const k = hi > lo ? (v - lo) / (hi - lo) : 0.5;
    return measure === "fail_rate" ? `rgba(214, 69, 65, ${0.12 + 0.75 * k})` : `rgba(37, 99, 235, ${0.12 + 0.75 * k})`;
  };
  return (
    <div className="grid">
      {rows.map((r) => (
        <button key={r.district} className={"tile" + (r.district === selected ? " sel" : "")}
          style={{ background: shade(r[measure] ?? 0) }} onClick={() => onPick?.(r.district)}
          title={`${r.district}: ${r.shops} точек, потенциал ${r.potential}, провалов ${r.fail_rate == null ? "—" : Math.round(r.fail_rate * 100) + "%"}`}>
          <b>{r.district}</b>
          <small>{measure === "fail_rate" ? (r.fail_rate == null ? "—" : Math.round(r.fail_rate * 100) + "%") : fmt(r.potential) + " шт."}</small>
        </button>))}
    </div>
  );
}
