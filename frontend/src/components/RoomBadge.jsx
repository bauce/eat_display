const AREA_STYLES = {
  A: "bg-sky-500/15 text-sky-400 border-sky-500/40 light-area-a",
  B: "bg-amber-500/15 text-amber-400 border-amber-500/40",
  C: "bg-emerald-500/15 text-emerald-400 border-emerald-500/40",
  D: "bg-violet-500/15 text-violet-400 border-violet-500/40",
};

const AREA_LIGHT_STYLES = {
  A: "bg-sky-100 text-sky-800 border-sky-300",
  B: "bg-amber-100 text-amber-800 border-amber-300",
  C: "bg-emerald-100 text-emerald-800 border-emerald-300",
  D: "bg-violet-100 text-violet-800 border-violet-300",
};

export default function RoomBadge({ roomName, size = "md", scheme = "dark" }) {
  const normalized = (roomName || "").trim().toUpperCase();
  const area = normalized.match(/^([A-Z])/)?.[1] || "OTHER";
  const palette = scheme === "light" ? AREA_LIGHT_STYLES : AREA_STYLES;
  const colorClass =
    palette[area] ||
    (scheme === "light"
      ? "bg-slate-200 text-slate-800 border-slate-300"
      : "bg-slate-700/40 text-slate-200 border-slate-600/60");

  const sizeClass =
    size === "lg"
      ? "px-3 py-1 text-xl font-extrabold rounded-xl min-w-[4.2rem]"
      : size === "sm"
        ? "px-2 py-0.5 text-xs font-bold rounded-md min-w-[2.75rem]"
        : "px-2.5 py-1 text-sm font-bold rounded-lg min-w-[3.25rem]";

  return (
    <span
      className={`tabular-nums inline-flex items-center justify-center border tracking-wide ${colorClass} ${sizeClass}`}
    >
      {normalized || "-"}
    </span>
  );
}
