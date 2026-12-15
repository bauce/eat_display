import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Columns3,
  Maximize2,
  Minimize2,
  Moon,
  RefreshCw,
  Rows3,
  Settings,
  Sun,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { api } from "../api";
import RoomBadge from "../components/RoomBadge";
import {
  getEffectiveScheme,
  getStoredColorScheme,
  toggleColorScheme,
} from "../utils/theme";

const MEAL_META = [
  {
    key: "breakfast",
    label: "早餐",
    en: "BREAKFAST",
    accentBorder: "border-amber-500/40",
    accentHeader: "bg-amber-500/10 text-amber-400",
    badgeBg: "bg-amber-500/20 text-amber-300",
  },
  {
    key: "lunch",
    label: "午餐",
    en: "LUNCH",
    accentBorder: "border-sky-500/40",
    accentHeader: "bg-sky-500/10 text-sky-400",
    badgeBg: "bg-sky-500/20 text-sky-300",
  },
  {
    key: "dinner",
    label: "晚餐",
    en: "DINNER",
    accentBorder: "border-indigo-500/40",
    accentHeader: "bg-indigo-500/10 text-indigo-400",
    badgeBg: "bg-indigo-500/20 text-indigo-300",
  },
];

function formatLocalDate(d = new Date()) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function addDays(dateStr, delta) {
  const [y, m, d] = dateStr.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  dt.setDate(dt.getDate() + delta);
  return formatLocalDate(dt);
}

function getNearestMealInfo(windows, now, isViewingToday) {
  if (!isViewingToday) {
    return { mealKey: "breakfast", statusLabel: "当日预览", isAfterDinner: false };
  }
  const bRange = windows?.breakfast || ["06:00", "09:30"];
  const lRange = windows?.lunch || ["10:00", "14:00"];
  const dRange = windows?.dinner || ["14:00", "21:00"];
  const hhmm = `${String(now.getHours()).padStart(2, "0")}:${String(
    now.getMinutes()
  ).padStart(2, "0")}`;

  if (hhmm <= bRange[1]) {
    return {
      mealKey: "breakfast",
      statusLabel: hhmm < bRange[0] ? "即将开餐" : "当前餐次",
      isAfterDinner: false,
    };
  }
  if (hhmm <= lRange[1]) {
    return {
      mealKey: "lunch",
      statusLabel: hhmm < lRange[0] ? "即将开餐" : "当前餐次",
      isAfterDinner: false,
    };
  }
  if (hhmm <= dRange[1]) {
    return {
      mealKey: "dinner",
      statusLabel: hhmm < dRange[0] ? "即将开餐" : "当前餐次",
      isAfterDinner: false,
    };
  }
  return {
    mealKey: "dinner",
    statusLabel: "今日最近一餐（已过餐点）",
    isAfterDinner: true,
  };
}

function SingleMealFocus({
  activeMealKey,
  nearestInfo,
  meals,
  manualMealKey,
  onSelectMeal,
  onResetAuto,
  onViewTomorrowBreakfast,
  onShowAllMeals,
  isViewingToday,
  fontScale,
  scheme,
  autoScroll,
}) {
  const scrollRef = useRef(null);
  const pausedRef = useRef(false);
  const meta = MEAL_META.find((m) => m.key === activeMealKey) || MEAL_META[0];
  const rooms = meals?.[activeMealKey] || [];

  useEffect(() => {
    if (!autoScroll) return;
    const el = scrollRef.current;
    if (!el) return;

    let direction = 1;
    const timer = window.setInterval(() => {
      if (pausedRef.current) return;
      if (el.scrollHeight <= el.clientHeight + 4) return;
      if (direction === 1 && el.scrollTop + el.clientHeight >= el.scrollHeight - 2) {
        direction = -1;
      } else if (direction === -1 && el.scrollTop <= 2) {
        direction = 1;
      }
      el.scrollTop += direction * 1;
    }, 45);

    return () => window.clearInterval(timer);
  }, [autoScroll, rooms, activeMealKey]);

  return (
    <section
      aria-label={`${meta.label}特殊用餐（聚焦视图）`}
      className="flex min-h-0 flex-1 flex-col rounded-2xl border ring-2 ring-sky-400/50 shadow-lg shadow-sky-500/10"
      style={{
        borderColor: "var(--accent-color)",
        backgroundColor: "var(--bg-surface)",
      }}
    >
      <header
        className={`flex flex-wrap items-center justify-between gap-3 rounded-t-2xl border-b px-6 py-4 ${meta.accentHeader}`}
        style={{ borderColor: "var(--border-subtle)" }}
      >
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-3xl font-extrabold tracking-wide">{meta.label}</h2>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-bold text-emerald-400">
            <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
            {manualMealKey ? "手动切换餐次" : nearestInfo.statusLabel}
          </span>
          <span
            className="tabular-nums rounded-full border px-3.5 py-1 text-sm font-bold"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
              color: "var(--text-primary)",
            }}
          >
            {rooms.length} 间
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {MEAL_META.map((m) => {
            const count = (meals?.[m.key] || []).length;
            const selected = m.key === activeMealKey;
            return (
              <button
                key={m.key}
                type="button"
                onClick={() => onSelectMeal(m.key)}
                className={`tabular-nums rounded-lg border px-3 py-1.5 text-sm font-semibold transition-colors ${
                  selected
                    ? "border-sky-500 bg-sky-600 text-white"
                    : "hover:opacity-80"
                }`}
                style={
                  selected
                    ? undefined
                    : {
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                        color: "var(--text-primary)",
                      }
                }
              >
                {m.label} ({count})
              </button>
            );
          })}

          {manualMealKey && (
            <button
              type="button"
              onClick={onResetAuto}
              className="rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-bold text-emerald-400 hover:bg-emerald-500/25"
            >
              自动跟随当前餐
            </button>
          )}

          {nearestInfo.isAfterDinner && isViewingToday && !manualMealKey && (
            <button
              type="button"
              onClick={onViewTomorrowBreakfast}
              className="rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-bold text-slate-950 hover:bg-amber-400"
            >
              查看明日早餐 →
            </button>
          )}

          <button
            type="button"
            onClick={onShowAllMeals}
            className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold hover:opacity-80"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
              color: "var(--text-primary)",
            }}
          >
            <Columns3 className="h-3.5 w-3.5 text-sky-400" />
            切换全天三餐
          </button>
        </div>
      </header>

      <div
        ref={scrollRef}
        onMouseEnter={() => {
          pausedRef.current = true;
        }}
        onMouseLeave={() => {
          pausedRef.current = false;
        }}
        className="scroller flex-1 overflow-y-auto p-5"
      >
        {rooms.length === 0 ? (
          <div
            className="flex h-full min-h-[260px] flex-col items-center justify-center rounded-xl border border-dashed p-8 text-center"
            style={{
              borderColor: "var(--border-subtle)",
              color: "var(--text-secondary)",
            }}
          >
            <p className="text-xl font-semibold">本餐暂无特殊用餐</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
            {rooms.map((roomEntry) => (
              <article
                key={roomEntry.room_name}
                className="rounded-2xl border p-4 transition-colors"
                style={{
                  borderColor: "var(--border-subtle)",
                  backgroundColor: "var(--bg-card)",
                }}
              >
                <div className="flex items-start gap-4">
                  <RoomBadge
                    roomName={roomEntry.room_name}
                    size="lg"
                    scheme={scheme}
                  />
                  <div className="min-w-0 flex-1 space-y-2.5">
                    {roomEntry.items.map((item) => (
                      <div
                        key={item.id}
                        className="flex flex-wrap items-baseline justify-between gap-2 border-b pb-2 last:border-b-0 last:pb-0"
                        style={{ borderColor: "var(--border-subtle)" }}
                      >
                        <p
                          className="font-bold leading-snug break-words"
                          style={{
                            fontSize: `${1.25 * fontScale}rem`,
                          }}
                        >
                          {item.eat_brief}
                        </p>
                        <div className="flex shrink-0 items-center gap-1.5">
                          {item.is_recurring ? (
                            <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-xs font-semibold text-emerald-400">
                              长期
                            </span>
                          ) : (
                            <span className="rounded-md bg-sky-500/15 px-2 py-0.5 text-xs font-semibold text-sky-400">
                              临时
                            </span>
                          )}
                          {item.source === "unconfigured" && (
                            <span className="rounded-md bg-amber-500/15 px-2 py-0.5 text-xs font-semibold text-amber-400">
                              待整理
                            </span>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function MealColumn({
  meta,
  rooms,
  isCurrentMeal,
  fontScale,
  scheme,
  autoScroll,
}) {
  const scrollRef = useRef(null);
  const pausedRef = useRef(false);

  useEffect(() => {
    if (!autoScroll) return;
    const el = scrollRef.current;
    if (!el) return;

    let direction = 1;
    const timer = window.setInterval(() => {
      if (pausedRef.current) return;
      if (el.scrollHeight <= el.clientHeight + 4) return;
      if (direction === 1 && el.scrollTop + el.clientHeight >= el.scrollHeight - 2) {
        direction = -1;
      } else if (direction === -1 && el.scrollTop <= 2) {
        direction = 1;
      }
      el.scrollTop += direction * 1;
    }, 45);

    return () => window.clearInterval(timer);
  }, [autoScroll, rooms]);

  return (
    <section
      aria-label={`${meta.label}特殊用餐`}
      className={`flex min-h-0 flex-col rounded-2xl border transition-shadow ${
        isCurrentMeal
          ? "ring-2 ring-sky-400/70 shadow-lg shadow-sky-500/10"
          : ""
      }`}
      style={{
        borderColor: isCurrentMeal ? "var(--accent-color)" : "var(--border-subtle)",
        backgroundColor: "var(--bg-surface)",
      }}
    >
      <header
        className={`flex items-center justify-between gap-3 rounded-t-2xl border-b px-5 py-3.5 ${meta.accentHeader}`}
        style={{ borderColor: "var(--border-subtle)" }}
      >
        <div className="flex items-center gap-3">
          <h2 className="text-2xl font-extrabold tracking-wide">{meta.label}</h2>
          {isCurrentMeal && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-xs font-bold text-emerald-400">
              <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
              当前餐次
            </span>
          )}
        </div>
        <span
          className="tabular-nums rounded-full border px-3 py-0.5 text-sm font-bold"
          style={{
            borderColor: "var(--border-subtle)",
            backgroundColor: "var(--bg-card)",
          }}
        >
          {rooms.length} 间
        </span>
      </header>

      <div
        ref={scrollRef}
        onMouseEnter={() => {
          pausedRef.current = true;
        }}
        onMouseLeave={() => {
          pausedRef.current = false;
        }}
        className="scroller flex-1 space-y-3 overflow-y-auto p-4"
      >
        {rooms.length === 0 ? (
          <div
            className="flex h-full min-h-[180px] flex-col items-center justify-center rounded-xl border border-dashed p-6 text-center"
            style={{
              borderColor: "var(--border-subtle)",
              color: "var(--text-secondary)",
            }}
          >
            <p className="text-base font-medium">本餐暂无特殊用餐</p>
          </div>
        ) : (
          rooms.map((roomEntry) => (
            <article
              key={roomEntry.room_name}
              className="rounded-xl border p-3.5 transition-colors"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-card)",
              }}
            >
              <div className="flex items-start gap-3.5">
                <RoomBadge
                  roomName={roomEntry.room_name}
                  size="lg"
                  scheme={scheme}
                />
                <div className="min-w-0 flex-1 space-y-2">
                  {roomEntry.items.map((item) => (
                    <div
                      key={item.id}
                      className="flex flex-wrap items-baseline justify-between gap-2 border-b pb-1.5 last:border-b-0 last:pb-0"
                      style={{ borderColor: "var(--border-subtle)" }}
                    >
                      <p
                        className="font-semibold leading-snug break-words"
                        style={{
                          fontSize: `${1.15 * fontScale}rem`,
                        }}
                      >
                        {item.eat_brief}
                      </p>
                      <div className="flex shrink-0 items-center gap-1.5">
                        {item.is_recurring ? (
                          <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-xs font-semibold text-emerald-400">
                            长期
                          </span>
                        ) : (
                          <span className="rounded-md bg-sky-500/15 px-2 py-0.5 text-xs font-semibold text-sky-400">
                            临时
                          </span>
                        )}
                        {item.source === "unconfigured" && (
                          <span className="rounded-md bg-amber-500/15 px-2 py-0.5 text-xs font-semibold text-amber-400">
                            待整理
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </article>
          ))
        )}
      </div>
    </section>
  );
}

export default function ScreenPage() {
  const [selectedDate, setSelectedDate] = useState(() => formatLocalDate());
  const [todayDate, setTodayDate] = useState(() => formatLocalDate());
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [now, setNow] = useState(() => new Date());
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [layoutMode, setLayoutMode] = useState("columns");
  const [displayMode, setDisplayMode] = useState("current_meal");
  const [manualMealKey, setManualMealKey] = useState(null);
  const [autoScroll, setAutoScroll] = useState(true);
  const [fontScale, setFontScale] = useState(1.0);
  const [scheme, setScheme] = useState(() => getEffectiveScheme());
  const fontInitializedRef = useRef(false);
  const displayModeInitializedRef = useRef(false);

  const loadScreen = useCallback(async (targetDate) => {
    try {
      const res = await api.getScreen(targetDate);
      setData(res);
      setError("");
      if (!fontInitializedRef.current && res?.config?.screen_font_scale) {
        fontInitializedRef.current = true;
        setFontScale(Number(res.config.screen_font_scale) || 1.0);
      }
      if (!displayModeInitializedRef.current && res?.config?.screen_display_mode) {
        displayModeInitializedRef.current = true;
        setDisplayMode(res.config.screen_display_mode);
      }
    } catch (err) {
      setError(err.message || "数据刷新失败，当前显示为上次缓存结果");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    loadScreen(selectedDate);
  }, [selectedDate, loadScreen]);

  // Auto-refresh on configured interval
  useEffect(() => {
    const intervalSec = data?.config?.refresh_interval_sec || 30;
    const timer = window.setInterval(() => {
      loadScreen(selectedDate);
    }, intervalSec * 1000);
    return () => window.clearInterval(timer);
  }, [selectedDate, data?.config?.refresh_interval_sec, loadScreen]);

  // Live clock + midnight rollover when viewing Today
  useEffect(() => {
    const timer = window.setInterval(() => {
      const currentNow = new Date();
      setNow(currentNow);
      const latestToday = formatLocalDate(currentNow);
      if (latestToday !== todayDate) {
        setTodayDate((prevToday) => {
          setSelectedDate((prevSel) =>
            prevSel === prevToday ? latestToday : prevSel
          );
          return latestToday;
        });
      }
    }, 1000);
    return () => window.clearInterval(timer);
  }, [todayDate]);

  // Sync theme changes across tabs and OS
  useEffect(() => {
    const onStorage = (e) => {
      if (e.key === "color-scheme") {
        setScheme(getEffectiveScheme(getStoredColorScheme()));
      }
    };
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onMqChange = () => {
      setScheme(getEffectiveScheme(getStoredColorScheme()));
    };
    window.addEventListener("storage", onStorage);
    mq.addEventListener("change", onMqChange);
    return () => {
      window.removeEventListener("storage", onStorage);
      mq.removeEventListener("change", onMqChange);
    };
  }, []);

  // Fullscreen state sync + keyboard shortcuts
  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener("fullscreenchange", onFsChange);
    return () => document.removeEventListener("fullscreenchange", onFsChange);
  }, []);

  const toggleFullscreen = useCallback(() => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  }, []);

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA") return;
      if (e.key === "ArrowLeft") setSelectedDate((d) => addDays(d, -1));
      if (e.key === "ArrowRight") setSelectedDate((d) => addDays(d, 1));
      if (e.key.toLowerCase() === "t") setSelectedDate(formatLocalDate());
      if (e.key.toLowerCase() === "f") toggleFullscreen();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [toggleFullscreen]);

  const tomorrowDate = useMemo(() => addDays(todayDate, 1), [todayDate]);
  const dayAfterDate = useMemo(() => addDays(todayDate, 2), [todayDate]);
  const isViewingToday = selectedDate === todayDate;
  const nearestInfo = getNearestMealInfo(
    data?.config?.meal_time_windows,
    now,
    isViewingToday
  );
  const currentMealKey = isViewingToday && !nearestInfo.isAfterDinner ? nearestInfo.mealKey : null;
  const focusedMealKey = manualMealKey || nearestInfo.mealKey;

  const handleSelectDate = (nextDate) => {
    setSelectedDate(nextDate);
    setManualMealKey(null);
  };

  const clockStr = now.toLocaleTimeString("zh-CN", {
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });

  const handleToggleTheme = () => {
    toggleColorScheme();
    setScheme(getEffectiveScheme());
  };

  return (
    <div className="flex h-dvh flex-col overflow-hidden">
      {/* Top Bar */}
      <header
        className="flex flex-wrap items-center justify-between gap-3 border-b px-5 py-3"
        style={{
          borderColor: "var(--border-subtle)",
          backgroundColor: "var(--bg-surface)",
        }}
      >
        <div className="flex items-center gap-4">
          <div>
            <h1 className="text-xl font-extrabold tracking-tight sm:text-2xl">
              {data?.config?.screen_title || "特殊用餐信息展示大屏"}
            </h1>
            <div
              className="mt-0.5 flex flex-wrap items-center gap-3 text-xs sm:text-sm"
              style={{ color: "var(--text-secondary)" }}
            >
              <span className="tabular-nums font-semibold">
                {selectedDate} {data?.weekday_label || ""}
              </span>
              <span className="tabular-nums font-mono font-semibold text-sky-400">
                {clockStr}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-emerald-400" />
                每 {data?.config?.refresh_interval_sec || 30}s 自动同步
              </span>
              {data?.stats && (
                <span className="tabular-nums">
                  当日涉及 {data.stats.total_rooms} 间 / {data.stats.total_items} 项
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Date switcher */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => handleSelectDate(addDays(selectedDate, -1))}
            className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-sm font-medium hover:opacity-80"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
            title="前一天 (←)"
          >
            <ChevronLeft className="h-4 w-4" />
            前一天
          </button>

          {[
            { label: "今天", val: todayDate },
            { label: "明天", val: tomorrowDate },
            { label: "后天", val: dayAfterDate },
          ].map((btn) => {
            const active = selectedDate === btn.val;
            return (
              <button
                key={btn.label}
                type="button"
                onClick={() => handleSelectDate(btn.val)}
                className={`rounded-lg border px-3 py-1.5 text-sm font-semibold transition-colors ${
                  active
                    ? "border-sky-500 bg-sky-600 text-white"
                    : "hover:opacity-80"
                }`}
                style={
                  active
                    ? undefined
                    : {
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }
                }
              >
                {btn.label}
              </button>
            );
          })}

          <button
            type="button"
            onClick={() => handleSelectDate(addDays(selectedDate, 1))}
            className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-sm font-medium hover:opacity-80"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
            title="后一天 (→)"
          >
            后一天
            <ChevronRight className="h-4 w-4" />
          </button>

          <label
            className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-sm"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            <Calendar className="h-4 w-4 text-sky-400" />
            <input
              type="date"
              aria-label="选择展示日期"
              value={selectedDate}
              onChange={(e) => e.target.value && handleSelectDate(e.target.value)}
              className="bg-transparent text-sm outline-none"
            />
          </label>
        </div>

        {/* Display Controls & Admin Link */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setFontScale((s) => Math.max(0.8, +(s - 0.1).toFixed(2)))}
            aria-label="减小字号"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border hover:opacity-80"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            <ZoomOut className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setFontScale((s) => Math.min(1.6, +(s + 0.1).toFixed(2)))}
            aria-label="增大字号"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border hover:opacity-80"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            <ZoomIn className="h-4 w-4" />
          </button>
          <div
            role="group"
            aria-label="餐次展示模式"
            className="inline-flex overflow-hidden rounded-lg border"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            {[
              { id: "current_meal", label: "当前一餐" },
              { id: "all_meals", label: "全天三餐" },
            ].map((opt) => {
              const active = displayMode === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setDisplayMode(opt.id)}
                  className={`px-3 py-1.5 text-xs font-semibold transition-colors ${
                    active ? "bg-sky-600 text-white" : "hover:opacity-80"
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
          {displayMode === "all_meals" && (
            <button
              type="button"
              onClick={() =>
                setLayoutMode((m) => (m === "columns" ? "stacked" : "columns"))
              }
              aria-label="切换布局"
              title={layoutMode === "columns" ? "切换为纵向布局" : "切换为三列并排"}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border hover:opacity-80"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-card)",
              }}
            >
              {layoutMode === "columns" ? (
                <Rows3 className="h-4 w-4" />
              ) : (
                <Columns3 className="h-4 w-4" />
              )}
            </button>
          )}
          <button
            type="button"
            onClick={() => setAutoScroll((v) => !v)}
            className={`rounded-lg border px-2.5 py-1.5 text-xs font-semibold ${
              autoScroll ? "border-emerald-500/40 text-emerald-400" : ""
            }`}
            style={{
              borderColor: autoScroll ? undefined : "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            {autoScroll ? "自动滚动:开" : "自动滚动:关"}
          </button>
          <button
            type="button"
            onClick={handleToggleTheme}
            aria-label="切换明暗主题"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border hover:opacity-80"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            {scheme === "dark" ? (
              <Sun className="h-4 w-4 text-amber-400" />
            ) : (
              <Moon className="h-4 w-4 text-sky-600" />
            )}
          </button>
          <button
            type="button"
            onClick={() => loadScreen(selectedDate)}
            aria-label="立即刷新"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border hover:opacity-80"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
          <button
            type="button"
            onClick={toggleFullscreen}
            aria-label="切换全屏"
            title="全屏 (F)"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border hover:opacity-80"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            {isFullscreen ? (
              <Minimize2 className="h-4 w-4" />
            ) : (
              <Maximize2 className="h-4 w-4" />
            )}
          </button>

          <Link
            to="/admin"
            className="relative inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-sky-500"
          >
            <Settings className="h-3.5 w-3.5" />
            管理后台
            {data?.stats?.unconfigured_count > 0 && (
              <span className="tabular-nums rounded-full bg-amber-400 px-1.5 py-0.5 text-[11px] font-extrabold text-slate-950">
                {data.stats.unconfigured_count}
              </span>
            )}
          </Link>
        </div>
      </header>

      {/* Preview Banner when not viewing Today */}
      {!isViewingToday && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-500/40 bg-amber-500/15 px-5 py-2 text-sm text-amber-300">
          <div className="flex items-center gap-2 font-semibold">
            <Calendar className="h-4 w-4" />
            <span>
              当前正在预览：{selectedDate}（{data?.weekday_label}），非今日实时配餐界面
            </span>
          </div>
          <button
            type="button"
            onClick={() => setSelectedDate(todayDate)}
            className="rounded-md bg-amber-500 px-3 py-1 text-xs font-bold text-slate-950 hover:bg-amber-400"
          >
            回到今天
          </button>
        </div>
      )}

      {/* Non-blocking sync warning */}
      {error && (
        <div className="flex items-center gap-2 border-b border-rose-500/40 bg-rose-500/15 px-5 py-2 text-sm text-rose-300">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Main Display Area */}
      {displayMode === "current_meal" ? (
        <main className="flex min-h-0 flex-1 p-4">
          <SingleMealFocus
            activeMealKey={focusedMealKey}
            nearestInfo={nearestInfo}
            meals={data?.meals}
            manualMealKey={manualMealKey}
            onSelectMeal={(key) => setManualMealKey(key)}
            onResetAuto={() => setManualMealKey(null)}
            onViewTomorrowBreakfast={() => {
              setSelectedDate(tomorrowDate);
              setManualMealKey("breakfast");
            }}
            onShowAllMeals={() => setDisplayMode("all_meals")}
            isViewingToday={isViewingToday}
            fontScale={fontScale}
            scheme={scheme}
            autoScroll={autoScroll}
          />
        </main>
      ) : (
        <main
          className={`min-h-0 flex-1 p-4 ${
            layoutMode === "columns"
              ? "grid grid-cols-1 gap-4 lg:grid-cols-3"
              : "scroller flex flex-col gap-4 overflow-y-auto"
          }`}
        >
          {MEAL_META.map((meta) => (
            <MealColumn
              key={meta.key}
              meta={meta}
              rooms={data?.meals?.[meta.key] || []}
              isCurrentMeal={currentMealKey === meta.key}
              fontScale={fontScale}
              scheme={scheme}
              autoScroll={autoScroll && layoutMode === "columns"}
            />
          ))}
        </main>
      )}
    </div>
  );
}
