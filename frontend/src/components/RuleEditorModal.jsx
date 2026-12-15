import { useEffect, useState } from "react";
import { Plus, Sparkles, Trash2 } from "lucide-react";
import AppDialog from "./AppDialog";
import RoomBadge from "./RoomBadge";
import { api } from "../api";

const WEEKDAY_OPTIONS = [
  { val: "1", label: "周一" },
  { val: "2", label: "周二" },
  { val: "3", label: "周三" },
  { val: "4", label: "周四" },
  { val: "5", label: "周五" },
  { val: "6", label: "周六" },
  { val: "7", label: "周日" },
];

function emptyRule(roomName = "", defaultDate = "") {
  const today = defaultDate || new Date().toISOString().slice(0, 10);
  return {
    id: null,
    room_name: roomName,
    eat_brief: "",
    meal_breakfast: true,
    meal_lunch: true,
    meal_dinner: true,
    is_recurring: false,
    recur_weekdays: null,
    start_date: today,
    end_date: today,
    is_enabled: true,
  };
}

export default function RuleEditorModal({
  open,
  onClose,
  record,
  manualRule,
  onSaved,
}) {
  const isManualCreate = !record && !manualRule;
  const isManualEdit = !record && Boolean(manualRule);

  const [rules, setRules] = useState([]);
  const [saving, setSaving] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");

    if (record) {
      if (record.rules && record.rules.length > 0) {
        setRules(
          record.rules.map((r) => ({
            ...r,
            recur_weekdays: r.recur_weekdays || null,
            end_date: r.end_date || "",
          }))
        );
      } else {
        // Auto-run offline parse preview for unconfigured record
        const fallbackDay = (record.apply_date || record.create_time || "").slice(0, 10);
        setRules([emptyRule(record.room_name, fallbackDay)]);
        setParsing(true);
        api
          .parsePreview(record.id)
          .then((res) => {
            if (res?.drafts?.length) {
              setRules(
                res.drafts.map((d) => ({
                  ...d,
                  end_date: d.end_date || "",
                }))
              );
            }
          })
          .catch(() => {})
          .finally(() => setParsing(false));
      }
    } else if (manualRule) {
      setRules([
        {
          ...manualRule,
          recur_weekdays: manualRule.recur_weekdays || null,
          end_date: manualRule.end_date || "",
        },
      ]);
    } else {
      setRules([emptyRule()]);
    }
  }, [open, record, manualRule]);

  const handleAutoExtract = async () => {
    if (!record) return;
    setParsing(true);
    setError("");
    try {
      const res = await api.parsePreview(record.id);
      if (res?.drafts?.length) {
        setRules(
          res.drafts.map((d) => ({
            ...d,
            end_date: d.end_date || "",
          }))
        );
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setParsing(false);
    }
  };

  const updateField = (idx, patch) => {
    setRules((prev) =>
      prev.map((item, i) => (i === idx ? { ...item, ...patch } : item))
    );
  };

  const toggleWeekday = (idx, dayVal) => {
    const current = (rules[idx].recur_weekdays || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const exists = current.includes(dayVal);
    const next = exists
      ? current.filter((d) => d !== dayVal)
      : [...current, dayVal].sort((a, b) => Number(a) - Number(b));
    updateField(idx, { recur_weekdays: next.length ? next.join(",") : null });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setError("");

    for (let i = 0; i < rules.length; i += 1) {
      const r = rules[i];
      if (!r.room_name.trim()) {
        setError(`第 ${i + 1} 条规则：请填写房间号`);
        return;
      }
      if (!r.eat_brief.trim()) {
        setError(`第 ${i + 1} 条规则：请填写用餐简写`);
        return;
      }
      if (!r.meal_breakfast && !r.meal_lunch && !r.meal_dinner) {
        setError(`第 ${i + 1} 条规则：请至少选择一个餐次`);
        return;
      }
      if (!r.start_date) {
        setError(`第 ${i + 1} 条规则：请设置开始日期`);
        return;
      }
      if (r.end_date && r.end_date < r.start_date) {
        setError(`第 ${i + 1} 条规则：结束日期不能早于开始日期`);
        return;
      }
    }

    const sanitized = rules.map((r) => ({
      id: r.id || null,
      room_name: r.room_name.trim().toUpperCase(),
      eat_brief: r.eat_brief.trim(),
      meal_breakfast: Boolean(r.meal_breakfast),
      meal_lunch: Boolean(r.meal_lunch),
      meal_dinner: Boolean(r.meal_dinner),
      is_recurring: Boolean(r.is_recurring),
      recur_weekdays: r.is_recurring ? r.recur_weekdays || null : null,
      start_date: r.start_date,
      end_date: r.end_date ? r.end_date : r.is_recurring ? null : r.start_date,
      is_enabled: Boolean(r.is_enabled),
    }));

    setSaving(true);
    try {
      if (record) {
        await api.saveRecordRules(record.id, sanitized);
      } else if (isManualEdit) {
        await api.updateRule(manualRule.id, sanitized[0]);
      } else {
        await api.createManualRule(sanitized[0]);
      }
      onSaved?.();
      onClose?.();
    } catch (err) {
      setError(err.message || "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const title = record
    ? `整理简写与规则 — 房间 ${record.room_name}`
    : isManualEdit
      ? `编辑手工规则 — 房间 ${manualRule.room_name}`
      : "新增特殊用餐规则";

  return (
    <AppDialog
      open={open}
      onClose={onClose}
      title={title}
      maxWidth="820px"
      footer={
        <>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border px-4 py-2 text-sm font-medium transition-opacity hover:opacity-80"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            取消
          </button>
          <button
            type="submit"
            form="rule-editor-form"
            disabled={saving}
            className="rounded-lg bg-sky-600 px-5 py-2 text-sm font-semibold text-white transition-colors hover:bg-sky-500 disabled:opacity-50"
          >
            {saving ? "保存中..." : "保存规则"}
          </button>
        </>
      }
    >
      <form id="rule-editor-form" onSubmit={handleSave} className="space-y-4">
        {record && (
          <div
            className="rounded-xl border p-4"
            style={{
              borderColor: "var(--border-subtle)",
              backgroundColor: "var(--bg-card)",
            }}
          >
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <RoomBadge roomName={record.room_name} size="sm" />
                <span className="text-xs" style={{ color: "var(--text-secondary)" }}>
                  原申请时间：{record.apply_date || record.create_time || "-"} · 状态：
                  {record.status === 2 ? "已执行（已接收）" : "待执行"}
                </span>
              </div>
              <button
                type="button"
                onClick={handleAutoExtract}
                disabled={parsing}
                className="inline-flex items-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/10 px-3 py-1.5 text-xs font-semibold text-sky-400 transition-colors hover:bg-sky-500/20"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {parsing ? "提取中..." : "一键智能提取"}
              </button>
            </div>
            <p className="whitespace-pre-wrap text-sm leading-relaxed">
              {record.suggest || "（无申请内容）"}
            </p>
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-400">
            {error}
          </div>
        )}

        <div className="space-y-4">
          {rules.map((rule, idx) => {
            const allMeals =
              rule.meal_breakfast && rule.meal_lunch && rule.meal_dinner;
            const selectedDays = (rule.recur_weekdays || "")
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean);

            return (
              <div
                key={idx}
                className="rounded-xl border p-4 space-y-3.5"
                style={{
                  borderColor: "var(--border-subtle)",
                  backgroundColor: "var(--bg-card)",
                }}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-sky-400">
                    规则 #{idx + 1}
                  </span>
                  <div className="flex items-center gap-3">
                    <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs">
                      <input
                        type="checkbox"
                        checked={rule.is_enabled}
                        onChange={(e) =>
                          updateField(idx, { is_enabled: e.target.checked })
                        }
                      />
                      启用上屏
                    </label>
                    {record && rules.length > 1 && (
                      <button
                        type="button"
                        onClick={() =>
                          setRules((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-rose-400 hover:bg-rose-500/10"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        移除
                      </button>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                  <div>
                    <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                      房间号
                    </label>
                    <input
                      type="text"
                      value={rule.room_name}
                      onChange={(e) =>
                        updateField(idx, { room_name: e.target.value })
                      }
                      placeholder="如 A15"
                      autoFocus={isManualCreate && idx === 0}
                      className="w-full rounded-lg border px-3 py-2 text-sm font-semibold uppercase"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-surface)",
                      }}
                    />
                  </div>
                  <div className="sm:col-span-3">
                    <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                      大屏展示简写（eat_brief）
                    </label>
                    <input
                      type="text"
                      value={rule.eat_brief}
                      onChange={(e) =>
                        updateField(idx, { eat_brief: e.target.value })
                      }
                      placeholder="例如：不吃辣椒 / 午餐红汤杂酱面+煎蛋"
                      autoFocus={!isManualCreate && idx === 0}
                      className="w-full rounded-lg border px-3 py-2 text-sm"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-surface)",
                      }}
                    />
                  </div>
                </div>

                <div>
                  <span className="mb-1.5 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                    适用餐次
                  </span>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        updateField(idx, {
                          meal_breakfast: !allMeals,
                          meal_lunch: !allMeals,
                          meal_dinner: !allMeals,
                        })
                      }
                      className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
                        allMeals
                          ? "border-sky-500 bg-sky-500/20 text-sky-400"
                          : "border-slate-600/40"
                      }`}
                    >
                      全选每餐
                    </button>
                    {[
                      ["meal_breakfast", "早餐"],
                      ["meal_lunch", "午餐"],
                      ["meal_dinner", "晚餐"],
                    ].map(([key, label]) => (
                      <label
                        key={key}
                        className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium"
                        style={{
                          borderColor: rule[key]
                            ? "var(--accent-color)"
                            : "var(--border-subtle)",
                          backgroundColor: "var(--bg-surface)",
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={rule[key]}
                          onChange={(e) =>
                            updateField(idx, { [key]: e.target.checked })
                          }
                        />
                        {label}
                      </label>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div>
                    <span className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                      周期类型
                    </span>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          updateField(idx, {
                            is_recurring: false,
                            end_date: rule.end_date || rule.start_date,
                            recur_weekdays: null,
                          })
                        }
                        className={`flex-1 rounded-lg border px-2.5 py-2 text-xs font-semibold ${
                          !rule.is_recurring
                            ? "border-sky-500 bg-sky-500/20 text-sky-400"
                            : ""
                        }`}
                        style={{
                          borderColor: !rule.is_recurring
                            ? undefined
                            : "var(--border-subtle)",
                        }}
                      >
                        单次 / 区间
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          updateField(idx, {
                            is_recurring: true,
                            end_date: "",
                          })
                        }
                        className={`flex-1 rounded-lg border px-2.5 py-2 text-xs font-semibold ${
                          rule.is_recurring
                            ? "border-emerald-500 bg-emerald-500/20 text-emerald-400"
                            : ""
                        }`}
                        style={{
                          borderColor: rule.is_recurring
                            ? undefined
                            : "var(--border-subtle)",
                        }}
                      >
                        长期循环
                      </button>
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                      开始日期
                    </label>
                    <input
                      type="date"
                      value={rule.start_date}
                      onChange={(e) =>
                        updateField(idx, { start_date: e.target.value })
                      }
                      className="w-full rounded-lg border px-3 py-1.5 text-sm"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-surface)",
                      }}
                    />
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                      结束日期 {rule.is_recurring ? "（留空=长期有效）" : ""}
                    </label>
                    <input
                      type="date"
                      value={rule.end_date || ""}
                      onChange={(e) =>
                        updateField(idx, { end_date: e.target.value })
                      }
                      className="w-full rounded-lg border px-3 py-1.5 text-sm"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-surface)",
                      }}
                    />
                  </div>
                </div>

                {rule.is_recurring && (
                  <div>
                    <span className="mb-1.5 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                      循环星期（全不选表示每天）
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {WEEKDAY_OPTIONS.map((opt) => {
                        const active = selectedDays.includes(opt.val);
                        return (
                          <button
                            key={opt.val}
                            type="button"
                            onClick={() => toggleWeekday(idx, opt.val)}
                            className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
                              active
                                ? "border-emerald-500 bg-emerald-500/20 text-emerald-400"
                                : ""
                            }`}
                            style={{
                              borderColor: active
                                ? undefined
                                : "var(--border-subtle)",
                            }}
                          >
                            {opt.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {record && (
          <button
            type="button"
            onClick={() =>
              setRules((prev) => [
                ...prev,
                emptyRule(
                  record.room_name,
                  (record.apply_date || record.create_time || "").slice(0, 10)
                ),
              ])
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-dashed px-4 py-2 text-xs font-semibold transition-opacity hover:opacity-80"
            style={{ borderColor: "var(--border-subtle)" }}
          >
            <Plus className="h-3.5 w-3.5" />
            拆分为多条规则（不同餐次或日期）
          </button>
        )}
      </form>
    </AppDialog>
  );
}
