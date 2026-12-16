import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  ClipboardList,
  DoorClosed,
  LogOut,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Settings,
  Trash2,
  UserPlus,
} from "lucide-react";
import { api } from "../api";
import AppDialog from "../components/AppDialog";
import RoomBadge from "../components/RoomBadge";
import RuleEditorModal from "../components/RuleEditorModal";

function formatMealSummary(rule) {
  const parts = [];
  if (rule.meal_breakfast) parts.push("早");
  if (rule.meal_lunch) parts.push("中");
  if (rule.meal_dinner) parts.push("晚");
  return parts.join(" / ") || "-";
}

export default function AdminPage() {
  const navigate = useNavigate();
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [activeTab, setActiveTab] = useState("records");

  // Records Tab State
  const [days, setDays] = useState(7);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [roomQuery, setRoomQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [configState, setConfigState] = useState("all");
  const [recurringFilter, setRecurringFilter] = useState("all");
  const [roomsFilter, setRoomsFilter] = useState("all");
  const [recordsData, setRecordsData] = useState(null);
  const [recordsLoading, setRecordsLoading] = useState(false);

  // Rule Editor Modal
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingRecord, setEditingRecord] = useState(null);
  const [editingManualRule, setEditingManualRule] = useState(null);

  // Rooms Tab State
  const [roomsData, setRoomsData] = useState(null);
  const [roomsLoading, setRoomsLoading] = useState(false);
  const [clearTargetRoom, setClearTargetRoom] = useState(null);
  const [clearRemark, setClearRemark] = useState("人员已离开");
  const [clearing, setClearing] = useState(false);

  // Settings Tab State
  const [sysConfig, setSysConfig] = useState(null);
  const [accounts, setAccounts] = useState([]);
  const [settingsMsg, setSettingsMsg] = useState("");
  const [pwdForm, setPwdForm] = useState({ oldPwd: "", newPwd: "" });
  const [newAdmin, setNewAdmin] = useState({
    username: "",
    display_name: "",
    password: "",
    role: "admin",
  });

  const [toast, setToast] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    window.setTimeout(() => setToast(""), 3500);
  };

  useEffect(() => {
    api
      .getMe()
      .then((res) => {
        setUser(res.user);
      })
      .catch(() => {
        navigate("/admin/login", { replace: true });
      })
      .finally(() => setAuthChecking(false));
  }, [navigate]);

  const loadRecords = useCallback(async () => {
    setRecordsLoading(true);
    try {
      const res = await api.getRecords({
        days: startDate || endDate ? 0 : days,
        start_date: startDate,
        end_date: endDate,
        room: roomQuery.trim(),
        status: statusFilter,
        config_state: configState,
        recurring: recurringFilter,
      });
      setRecordsData(res);
    } catch (err) {
      if (err.status === 401) navigate("/admin/login", { replace: true });
    } finally {
      setRecordsLoading(false);
    }
  }, [days, startDate, endDate, roomQuery, statusFilter, configState, recurringFilter, navigate]);

  const loadRooms = useCallback(async () => {
    setRoomsLoading(true);
    try {
      const res = await api.getRooms();
      setRoomsData(res);
    } catch (err) {
      if (err.status === 401) navigate("/admin/login", { replace: true });
    } finally {
      setRoomsLoading(false);
    }
  }, [navigate]);

  const loadSettings = useCallback(async () => {
    try {
      const res = await api.getAdminConfig();
      setSysConfig(res.config);
      setAccounts(res.accounts || []);
    } catch (err) {
      if (err.status === 401) navigate("/admin/login", { replace: true });
    }
  }, [navigate]);

  useEffect(() => {
    if (!user) return;
    if (activeTab === "records") loadRecords();
    if (activeTab === "rooms") loadRooms();
    if (activeTab === "settings") loadSettings();
  }, [user, activeTab, loadRecords, loadRooms, loadSettings]);

  const handleLogout = async () => {
    await api.logout();
    navigate("/admin/login", { replace: true });
  };

  const handleConfirmClearRoom = async () => {
    if (!clearTargetRoom) return;
    setClearing(true);
    try {
      await api.clearRoom(clearTargetRoom, clearRemark);
      showToast(`已清退房间 ${clearTargetRoom}，该房间不再上屏显示`);
      setClearTargetRoom(null);
      loadRooms();
      loadRecords();
    } catch (err) {
      showToast(err.message);
    } finally {
      setClearing(false);
    }
  };

  const handleRestoreRoom = async (roomName) => {
    try {
      await api.restoreRoom(roomName, true);
      showToast(`已撤回房间 ${roomName} 的清退状态`);
      loadRooms();
      loadRecords();
    } catch (err) {
      showToast(err.message);
    }
  };

  const handleSaveConfig = async (e) => {
    e.preventDefault();
    setSettingsMsg("");
    try {
      const res = await api.updateConfig({
        screen_title: sysConfig.screen_title,
        refresh_interval_sec: Number(sysConfig.refresh_interval_sec),
        default_admin_days: Number(sysConfig.default_admin_days),
        show_unconfigured_on_screen: Boolean(sysConfig.show_unconfigured_on_screen),
        screen_theme: sysConfig.screen_theme,
        screen_font_scale: Number(sysConfig.screen_font_scale),
        screen_display_mode: sysConfig.screen_display_mode || "current_meal",
        system_enable_date: sysConfig.system_enable_date_raw ?? sysConfig.system_enable_date ?? "",
        meal_time_windows: sysConfig.meal_time_windows,
      });
      setSysConfig(res.config);
      showToast("系统配置已保存");
    } catch (err) {
      setSettingsMsg(err.message);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setSettingsMsg("");
    try {
      await api.changePassword(pwdForm.oldPwd, pwdForm.newPwd);
      setPwdForm({ oldPwd: "", newPwd: "" });
      setUser((u) => ({ ...u, is_default_password: false }));
      showToast("密码修改成功");
    } catch (err) {
      setSettingsMsg(err.message);
    }
  };

  const handleCreateAccount = async (e) => {
    e.preventDefault();
    setSettingsMsg("");
    try {
      const res = await api.createAccount(newAdmin);
      setAccounts(res.accounts);
      setNewAdmin({ username: "", display_name: "", password: "", role: "admin" });
      showToast("管理员账号已添加");
    } catch (err) {
      setSettingsMsg(err.message);
    }
  };

  const handleDeleteAccount = async (username) => {
    try {
      const res = await api.deleteAccount(username);
      setAccounts(res.accounts);
      showToast(`已移除管理员 ${username}`);
    } catch (err) {
      setSettingsMsg(err.message);
    }
  };

  if (authChecking) {
    return (
      <div className="flex min-h-dvh items-center justify-center text-sm" style={{ color: "var(--text-secondary)" }}>
        正在校验登录状态...
      </div>
    );
  }

  return (
    <div className="min-h-dvh pb-12">
      {/* Top Bar */}
      <header
        className="sticky top-0 z-10 border-b px-5 py-3.5 backdrop-blur"
        style={{
          borderColor: "var(--border-subtle)",
          backgroundColor: "var(--bg-surface)",
        }}
      >
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-sm font-semibold hover:opacity-80"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-card)",
              }}
            >
              <ArrowLeft className="h-4 w-4" />
              展示大屏
            </Link>
            <div>
              <h1 className="text-lg font-bold">特殊用餐管理后台</h1>
              <p className="text-xs" style={{ color: "var(--text-secondary)" }}>
                当前操作员：{user?.display_name}（{user?.username}）
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {[
              { id: "records", label: "执行与简写管理", icon: ClipboardList },
              { id: "rooms", label: "房间管理（清退）", icon: DoorClosed },
              { id: "settings", label: "系统配置与账号", icon: Settings },
            ].map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-2 text-sm font-semibold transition-colors ${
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
                  <Icon className="h-4 w-4" />
                  {tab.label}
                </button>
              );
            })}

            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium text-rose-400 hover:bg-rose-500/10"
              style={{ borderColor: "var(--border-subtle)" }}
            >
              <LogOut className="h-4 w-4" />
              退出
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto mt-5 max-w-7xl space-y-5 px-4 sm:px-6">
        {user?.is_default_password && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-sm text-amber-300">
            <span>当前仍在使用默认初始密码 admin123，建议及时修改。</span>
            <button
              type="button"
              onClick={() => setActiveTab("settings")}
              className="rounded-lg bg-amber-500 px-3 py-1 text-xs font-bold text-slate-950"
            >
              前往改密
            </button>
          </div>
        )}

        {toast && (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-4 py-2.5 text-sm font-medium text-emerald-300">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{toast}</span>
          </div>
        )}

        {/* TAB 1: RECORDS */}
        {activeTab === "records" && (
          <div className="space-y-5">
            {recordsData?.summary && (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  {
                    label: "当前查询结果",
                    val: recordsData.summary.total_in_range,
                    sub: `原表有效累计 ${recordsData.summary.total_all_records} 条`,
                  },
                  {
                    label: "已执行（已接收）",
                    val: recordsData.summary.status_2_count,
                    sub: "可上屏范围",
                  },
                  {
                    label: "待整理（已接收）",
                    val: recordsData.summary.unconfigured_status2_count,
                    sub: "有效范围内未写简写",
                  },
                  {
                    label: "生效长期循环",
                    val: recordsData.summary.active_recurring_count,
                    sub: "点击筛选全部长期记录",
                    onClick: () => {
                      setStartDate("");
                      setEndDate("");
                      setDays(0);
                      setRecurringFilter("recurring");
                    },
                  },
                ].map((card) => (
                  <div
                    key={card.label}
                    onClick={card.onClick}
                    className={`rounded-xl border p-4 ${
                      card.onClick ? "cursor-pointer transition-colors hover:border-sky-500/60" : ""
                    }`}
                    style={{
                      borderColor: "var(--border-subtle)",
                      backgroundColor: "var(--bg-surface)",
                    }}
                  >
                    <p className="text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                      {card.label}
                    </p>
                    <p className="tabular-nums mt-1 text-2xl font-extrabold">{card.val}</p>
                    <p className="mt-0.5 text-xs" style={{ color: "var(--text-secondary)" }}>
                      {card.sub}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {/* Filter bar */}
            <div
              className="flex flex-wrap items-end gap-3 rounded-xl border p-4"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-surface)",
              }}
            >
              <div>
                <span className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  时间范围（默认近7天）
                </span>
                <div className="flex gap-1.5">
                  {[
                    { label: "近7天", val: 7 },
                    { label: "近30天", val: 30 },
                    { label: "全部", val: 0 },
                  ].map((preset) => {
                    const active = !startDate && !endDate && days === preset.val;
                    return (
                      <button
                        key={preset.label}
                        type="button"
                        onClick={() => {
                          setStartDate("");
                          setEndDate("");
                          setDays(preset.val);
                        }}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-semibold ${
                          active ? "border-sky-500 bg-sky-600 text-white" : ""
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
                        {preset.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  起始日
                </label>
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="rounded-lg border px-2.5 py-1.5 text-xs"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  结束日
                </label>
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="rounded-lg border px-2.5 py-1.5 text-xs"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  房间号
                </label>
                <div className="relative">
                  <Search
                    className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5"
                    style={{ color: "var(--text-secondary)" }}
                  />
                  <input
                    type="text"
                    value={roomQuery}
                    onChange={(e) => setRoomQuery(e.target.value)}
                    placeholder="如 A15"
                    className="w-28 rounded-lg border py-1.5 pl-8 pr-2.5 text-xs uppercase"
                    style={{
                      borderColor: "var(--border-subtle)",
                      backgroundColor: "var(--bg-card)",
                    }}
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  原表状态
                </label>
                <select
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="rounded-lg border px-2.5 py-1.5 text-xs"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                >
                  <option value="all">全部状态</option>
                  <option value="2">已执行（已接收）</option>
                  <option value="1">待执行（未接收）</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  简写整理
                </label>
                <select
                  value={configState}
                  onChange={(e) => setConfigState(e.target.value)}
                  className="rounded-lg border px-2.5 py-1.5 text-xs"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                >
                  <option value="all">全部</option>
                  <option value="unconfigured">待整理</option>
                  <option value="configured">已整理</option>
                </select>
              </div>

              <div>
                <span className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  周期类型
                </span>
                <div
                  role="group"
                  aria-label="周期类型筛选"
                  className="inline-flex overflow-hidden rounded-lg border"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                >
                  {[
                    { id: "all", label: "全部" },
                    { id: "recurring", label: "长期" },
                  ].map((opt) => {
                    const active = recurringFilter === opt.id;
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        aria-pressed={active}
                        onClick={() => setRecurringFilter(opt.id)}
                        className={`px-3 py-1.5 text-xs font-semibold transition-colors ${
                          active ? "bg-sky-600 text-white" : "hover:opacity-80"
                        }`}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="ml-auto">
                <button
                  type="button"
                  onClick={() => {
                    setEditingRecord(null);
                    setEditingManualRule(null);
                    setEditorOpen(true);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
                >
                  <Plus className="h-3.5 w-3.5" />
                  手工新增规则
                </button>
              </div>
            </div>

            {/* Records Table */}
            {recordsData?.filters?.system_enable_date && (
              <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-xs" style={{ color: "var(--text-secondary)" }}>
                <span>
                  已自动过滤 <strong className="text-sky-400">{recordsData.filters.system_enable_date}</strong> 之前的原表历史遗留数据（可在「系统配置与账号」调整启用时间）
                </span>
              </div>
            )}

            {recordsLoading && !recordsData ? (
              <div className="py-12 text-center text-sm" style={{ color: "var(--text-secondary)" }}>
                加载记录中...
              </div>
            ) : recordsData?.records?.length === 0 ? (
              <div
                className="rounded-2xl border border-dashed p-10 text-center"
                style={{
                  borderColor: "var(--border-subtle)",
                  backgroundColor: "var(--bg-surface)",
                }}
              >
                <p className="text-base font-semibold">当前筛选范围内暂无申请记录</p>
                <p className="mt-1 text-sm" style={{ color: "var(--text-secondary)" }}>
                  {recordsData?.summary?.total_all_records > 0
                    ? `原表中共有 ${recordsData.summary.total_all_records} 条历史申请记录`
                    : "暂无数据"}
                </p>
                {days !== 0 && recordsData?.summary?.total_all_records > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setStartDate("");
                      setEndDate("");
                      setDays(0);
                    }}
                    className="mt-4 rounded-lg bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
                  >
                    查看全部历史记录
                  </button>
                )}
              </div>
            ) : (
              <div
                tabIndex={0}
                role="region"
                aria-labelledby="records-table-caption"
                className="table-wrapper scroller"
              >
                <table className="records-table">
                  <caption id="records-table-caption" className="sr-only">
                    特殊用餐申请与执行情况列表
                  </caption>
                  <thead>
                    <tr>
                      <th>房间号</th>
                      <th>申请内容（原文）</th>
                      <th>申请执行时间</th>
                      <th>申请人 / 部门</th>
                      <th>原表状态与执行</th>
                      <th>已整理简写与规则</th>
                      <th>操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recordsData?.records?.map((rec) => (
                      <tr key={rec.id}>
                        <th scope="row">
                          <RoomBadge roomName={rec.room_name} size="sm" />
                          <div className="mt-1 text-[11px] font-normal" style={{ color: "var(--text-secondary)" }}>
                            #{rec.id}
                          </div>
                        </th>
                        <td className="max-w-xs">
                          <p className="whitespace-pre-wrap leading-relaxed">{rec.suggest || "-"}</p>
                          {rec.remarks && (
                            <p className="mt-1 text-xs" style={{ color: "var(--text-secondary)" }}>
                              备注：{rec.remarks}
                            </p>
                          )}
                        </td>
                        <td className="whitespace-nowrap text-xs">
                          <div>{rec.apply_date || "-"}</div>
                          <div className="mt-1" style={{ color: "var(--text-secondary)" }}>
                            提交：{rec.create_time || "-"}
                          </div>
                        </td>
                        <td className="whitespace-nowrap text-xs">
                          <div>{rec.create_user_fullname || "-"}</div>
                          <div style={{ color: "var(--text-secondary)" }}>
                            {rec.dept_name || "-"}
                          </div>
                        </td>
                        <td className="whitespace-nowrap text-xs">
                          {rec.status === 2 ? (
                            <span className="inline-flex rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-400">
                              已执行（已接收）
                            </span>
                          ) : (
                            <span className="inline-flex rounded-full bg-slate-500/20 px-2.5 py-0.5 font-semibold text-slate-300">
                              待执行（未上屏）
                            </span>
                          )}
                          {rec.execute_report && (
                            <p className="mt-1 max-w-[160px] whitespace-normal" style={{ color: "var(--text-secondary)" }}>
                              {rec.execute_report}
                            </p>
                          )}
                        </td>
                        <td className="min-w-[220px]">
                          {rec.rules?.length > 0 ? (
                            <div className="space-y-2">
                              {rec.rules.map((r) => (
                                <div
                                  key={r.id}
                                  className={`rounded-lg border p-2 text-xs ${
                                    r.is_enabled ? "" : "opacity-50 line-through"
                                  }`}
                                  style={{
                                    borderColor: "var(--border-subtle)",
                                    backgroundColor: "var(--bg-card)",
                                  }}
                                >
                                  <div className="font-semibold">{r.eat_brief}</div>
                                  <div className="mt-1 flex flex-wrap gap-1.5" style={{ color: "var(--text-secondary)" }}>
                                    <span>[{formatMealSummary(r)}]</span>
                                    <span>
                                      {r.is_recurring
                                        ? `长期(${r.start_date}起${r.end_date ? `至${r.end_date}` : ""})`
                                        : r.end_date && r.end_date !== r.start_date
                                          ? `${r.start_date} ~ ${r.end_date}`
                                          : r.start_date}
                                    </span>
                                  </div>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <span className="inline-flex rounded-md bg-amber-500/15 px-2 py-1 text-xs font-medium text-amber-400">
                              {rec.status === 2 ? "未整理（已按智能提取兜底）" : "未整理"}
                            </span>
                          )}
                        </td>
                        <td className="whitespace-nowrap">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingManualRule(null);
                              setEditingRecord(rec);
                              setEditorOpen(true);
                            }}
                            className="inline-flex items-center gap-1 rounded-lg bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-500"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                            {rec.is_configured ? "编辑规则" : "整理简写"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* Manual Standalone Rules */}
            {recordsData?.manual_rules?.length > 0 && (
              <div
                className="rounded-2xl border p-4"
                style={{
                  borderColor: "var(--border-subtle)",
                  backgroundColor: "var(--bg-surface)",
                }}
              >
                <h2 className="mb-3 text-sm font-bold">手工补录规则（不依赖原表）</h2>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                  {recordsData.manual_rules.map((rule) => (
                    <div
                      key={rule.id}
                      className="flex items-start justify-between gap-3 rounded-xl border p-3"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <RoomBadge roomName={rule.room_name} size="sm" />
                          <span className="text-sm font-semibold">{rule.eat_brief}</span>
                          {!rule.is_enabled && (
                            <span className="text-xs text-rose-400">已停用</span>
                          )}
                        </div>
                        <p className="text-xs" style={{ color: "var(--text-secondary)" }}>
                          餐次：{formatMealSummary(rule)} ·{" "}
                          {rule.is_recurring
                            ? `长期循环 (${rule.start_date}起${rule.end_date ? `至${rule.end_date}` : ""})`
                            : `${rule.start_date}${rule.end_date ? ` ~ ${rule.end_date}` : ""}`}
                        </p>
                      </div>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingRecord(null);
                            setEditingManualRule(rule);
                            setEditorOpen(true);
                          }}
                          className="rounded-md border px-2 py-1 text-xs hover:opacity-80"
                          style={{ borderColor: "var(--border-subtle)" }}
                        >
                          编辑
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await api.deleteRule(rule.id);
                            showToast("已删除手工规则");
                            loadRecords();
                          }}
                          className="rounded-md p-1 text-rose-400 hover:bg-rose-500/10"
                          aria-label="删除规则"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: ROOMS */}
        {activeTab === "rooms" && (
          <div className="space-y-6">
            <div
              className="rounded-2xl border p-5"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-surface)",
              }}
            >
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold">当前有特殊用餐的房间</h2>
                  <p className="text-xs" style={{ color: "var(--text-secondary)" }}>
                    当人员离开后点击“清退房间（人走了）”，系统将自动停用该房间所有生效规则并在大屏移除（原表数据保持只读完整）。
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <div
                    role="group"
                    aria-label="房间规则周期筛选"
                    className="inline-flex overflow-hidden rounded-lg border"
                    style={{
                      borderColor: "var(--border-subtle)",
                      backgroundColor: "var(--bg-card)",
                    }}
                  >
                    {[
                      { id: "all", label: "全部" },
                      { id: "recurring", label: "长期" },
                    ].map((opt) => {
                      const active = roomsFilter === opt.id;
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          aria-pressed={active}
                          onClick={() => setRoomsFilter(opt.id)}
                          className={`px-3 py-1 text-xs font-semibold transition-colors ${
                            active ? "bg-sky-600 text-white" : "hover:opacity-80"
                          }`}
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>
                  <span className="text-xs font-semibold" style={{ color: "var(--text-secondary)" }}>
                    共 {(roomsData?.active_rooms || []).filter((r) => roomsFilter !== "recurring" || r.recurring_count > 0).length} 个房间
                  </span>
                </div>
              </div>

              {roomsLoading && !roomsData ? (
                <p className="py-8 text-center text-sm" style={{ color: "var(--text-secondary)" }}>
                  加载房间中...
                </p>
              ) : (roomsData?.active_rooms || []).filter((r) => roomsFilter !== "recurring" || r.recurring_count > 0).length === 0 ? (
                <p className="py-8 text-center text-sm" style={{ color: "var(--text-secondary)" }}>
                  当前没有符合条件的特殊用餐房间
                </p>
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {(roomsData?.active_rooms || [])
                    .filter((r) => roomsFilter !== "recurring" || r.recurring_count > 0)
                    .map((room) => (
                    <div
                      key={room.room_name}
                      className="flex flex-col justify-between gap-3 rounded-xl border p-4"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    >
                      <div className="space-y-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <RoomBadge roomName={room.room_name} size="md" />
                          <button
                            type="button"
                            onClick={() => {
                              setClearRemark("人员已离开");
                              setClearTargetRoom(room.room_name);
                            }}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-semibold text-rose-400 hover:bg-rose-500/20"
                          >
                            <DoorClosed className="h-3.5 w-3.5" />
                            清退房间（人走了）
                          </button>
                        </div>

                        {room.rules.map((r) => (
                          <div
                            key={r.id}
                            className="rounded-lg border px-3 py-2 text-xs"
                            style={{
                              borderColor: "var(--border-subtle)",
                              backgroundColor: "var(--bg-surface)",
                            }}
                          >
                            <span className="font-semibold">{r.eat_brief}</span>
                            <span className="ml-2" style={{ color: "var(--text-secondary)" }}>
                              [{formatMealSummary(r)}] {r.is_recurring ? "长期循环" : r.start_date}
                            </span>
                          </div>
                        ))}

                        {room.unconfigured_records.map((u) => (
                          <div
                            key={u.id}
                            className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs"
                          >
                            <span className="font-semibold text-amber-300">未整理(已接收)：</span>
                            <span>{u.suggest}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Cleared Rooms History */}
            <div
              className="rounded-2xl border p-5"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-surface)",
              }}
            >
              <h2 className="mb-3 text-base font-bold">已清退房间历史</h2>
              {roomsData?.cleared_rooms?.length === 0 ? (
                <p className="text-xs" style={{ color: "var(--text-secondary)" }}>
                  暂无清退记录
                </p>
              ) : (
                <div className="space-y-2">
                  {roomsData?.cleared_rooms?.map((c) => (
                    <div
                      key={c.room_name}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    >
                      <div className="flex flex-wrap items-center gap-3">
                        <RoomBadge roomName={c.room_name} size="sm" />
                        <span className="text-xs" style={{ color: "var(--text-secondary)" }}>
                          清退时间：{c.cleared_at} · 操作人：{c.cleared_by || "-"} · 备注：{c.remark || "-"}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleRestoreRoom(c.room_name)}
                        className="inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 text-xs font-semibold hover:opacity-80"
                        style={{ borderColor: "var(--border-subtle)" }}
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        撤回清退
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 3: SETTINGS & ACCOUNTS */}
        {activeTab === "settings" && sysConfig && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <form
              onSubmit={handleSaveConfig}
              className="space-y-4 rounded-2xl border p-5"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-surface)",
              }}
            >
              <h2 className="text-base font-bold">大屏与系统配置（ext_config）</h2>
              {settingsMsg && (
                <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-400">
                  {settingsMsg}
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  大屏标题
                </label>
                <input
                  type="text"
                  value={sysConfig.screen_title}
                  onChange={(e) =>
                    setSysConfig({ ...sysConfig, screen_title: e.target.value })
                  }
                  className="w-full rounded-lg border px-3 py-2 text-sm"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                    大屏自动刷新（秒）
                  </label>
                  <input
                    type="number"
                    min={5}
                    max={600}
                    value={sysConfig.refresh_interval_sec}
                    onChange={(e) =>
                      setSysConfig({
                        ...sysConfig,
                        refresh_interval_sec: e.target.value,
                      })
                    }
                    className="w-full rounded-lg border px-3 py-2 text-sm"
                    style={{
                      borderColor: "var(--border-subtle)",
                      backgroundColor: "var(--bg-card)",
                    }}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                    管理页默认查看天数
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={365}
                    value={sysConfig.default_admin_days}
                    onChange={(e) =>
                      setSysConfig({
                        ...sysConfig,
                        default_admin_days: e.target.value,
                      })
                    }
                    className="w-full rounded-lg border px-3 py-2 text-sm"
                    style={{
                      borderColor: "var(--border-subtle)",
                      backgroundColor: "var(--bg-card)",
                    }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                    大屏默认展示模式
                  </label>
                  <select
                    value={sysConfig.screen_display_mode || "current_meal"}
                    onChange={(e) =>
                      setSysConfig({
                        ...sysConfig,
                        screen_display_mode: e.target.value,
                      })
                    }
                    className="w-full rounded-lg border px-3 py-2 text-sm"
                    style={{
                      borderColor: "var(--border-subtle)",
                      backgroundColor: "var(--bg-card)",
                    }}
                  >
                    <option value="current_meal">仅显示当前最近的一餐（推荐）</option>
                    <option value="all_meals">同时显示早中晚三餐</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                    默认大屏字号缩放（0.8 ~ 1.6）
                  </label>
                  <input
                    type="number"
                    step="0.05"
                    min={0.75}
                    max={1.6}
                    value={sysConfig.screen_font_scale}
                    onChange={(e) =>
                      setSysConfig({
                        ...sysConfig,
                        screen_font_scale: e.target.value,
                      })
                    }
                    className="w-full rounded-lg border px-3 py-2 text-sm"
                    style={{
                      borderColor: "var(--border-subtle)",
                      backgroundColor: "var(--bg-card)",
                    }}
                  />
                </div>
              </div>

              <div>
                <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                  <label className="text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                    系统启用时间（过滤此日期之前的原表遗留数据）
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      setSysConfig({
                        ...sysConfig,
                        system_enable_date_raw: "",
                        system_enable_date: sysConfig.system_default_enable_date,
                      })
                    }
                    className="text-xs font-semibold text-sky-400 hover:underline"
                  >
                    恢复默认（部署前1周：{sysConfig.system_default_enable_date}）
                  </button>
                </div>
                <input
                  type="date"
                  value={sysConfig.system_enable_date || ""}
                  onChange={(e) => {
                    const val = e.target.value;
                    setSysConfig({
                      ...sysConfig,
                      system_enable_date_raw: val,
                      system_enable_date: val || sysConfig.system_default_enable_date,
                    });
                  }}
                  className="w-full rounded-lg border px-3 py-2 text-sm"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                />
                <p className="mt-1 text-xs" style={{ color: "var(--text-secondary)" }}>
                  {sysConfig.system_enable_date_raw
                    ? `当前已指定从 ${sysConfig.system_enable_date_raw} 起生效，此前原表旧记录不参与大屏和后台统计。`
                    : `当前使用默认值（部署日 ${sysConfig.system_deployed_date} 的 1 周前，即 ${sysConfig.system_default_enable_date}），保存后生效。`}
                </p>
              </div>

              <div className="space-y-2">
                <span className="block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
                  早 / 中 / 晚 高亮时段配置
                </span>
                {[
                  ["breakfast", "早餐时段"],
                  ["lunch", "午餐时段"],
                  ["dinner", "晚餐时段"],
                ].map(([key, label]) => (
                  <div key={key} className="flex items-center gap-2 text-xs">
                    <span className="w-16 font-semibold">{label}</span>
                    <input
                      type="time"
                      value={sysConfig.meal_time_windows?.[key]?.[0] || "06:00"}
                      onChange={(e) =>
                        setSysConfig({
                          ...sysConfig,
                          meal_time_windows: {
                            ...sysConfig.meal_time_windows,
                            [key]: [
                              e.target.value,
                              sysConfig.meal_time_windows?.[key]?.[1] || "09:30",
                            ],
                          },
                        })
                      }
                      className="rounded-lg border px-2 py-1"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    />
                    <span>至</span>
                    <input
                      type="time"
                      value={sysConfig.meal_time_windows?.[key]?.[1] || "09:30"}
                      onChange={(e) =>
                        setSysConfig({
                          ...sysConfig,
                          meal_time_windows: {
                            ...sysConfig.meal_time_windows,
                            [key]: [
                              sysConfig.meal_time_windows?.[key]?.[0] || "06:00",
                              e.target.value,
                            ],
                          },
                        })
                      }
                      className="rounded-lg border px-2 py-1"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    />
                  </div>
                ))}
              </div>

              <label
                className="flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 text-xs"
                style={{
                  borderColor: "var(--border-subtle)",
                  backgroundColor: "var(--bg-card)",
                }}
              >
                <input
                  type="checkbox"
                  className="mt-0.5"
                  checked={Boolean(sysConfig.show_unconfigured_on_screen)}
                  onChange={(e) =>
                    setSysConfig({
                      ...sysConfig,
                      show_unconfigured_on_screen: e.target.checked,
                    })
                  }
                />
                <span>
                  <strong>未整理记录兜底上屏（仅原表 status=2 已执行/已接收）</strong>
                  <br />
                  开启后，尚未手动写简写但原表已接收的记录，会由系统自动提取简写和日期展示到大屏并标“待整理”；原表待执行（status=1）记录不会上屏。
                </span>
              </label>

              <button
                type="submit"
                className="rounded-xl bg-sky-600 px-5 py-2 text-sm font-semibold text-white hover:bg-sky-500"
              >
                保存系统配置
              </button>
            </form>

            {/* Account & Password Management */}
            <div className="space-y-6">
              <form
                onSubmit={handleChangePassword}
                className="space-y-3 rounded-2xl border p-5"
                style={{
                  borderColor: "var(--border-subtle)",
                  backgroundColor: "var(--bg-surface)",
                }}
              >
                <h2 className="text-base font-bold">修改当前账号密码</h2>
                <input
                  type="password"
                  required
                  placeholder="原密码"
                  value={pwdForm.oldPwd}
                  onChange={(e) => setPwdForm({ ...pwdForm, oldPwd: e.target.value })}
                  className="w-full rounded-lg border px-3 py-2 text-sm"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                />
                <input
                  type="password"
                  required
                  minLength={6}
                  placeholder="新密码（至少 6 位）"
                  value={pwdForm.newPwd}
                  onChange={(e) => setPwdForm({ ...pwdForm, newPwd: e.target.value })}
                  className="w-full rounded-lg border px-3 py-2 text-sm"
                  style={{
                    borderColor: "var(--border-subtle)",
                    backgroundColor: "var(--bg-card)",
                  }}
                />
                <button
                  type="submit"
                  className="rounded-xl bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500"
                >
                  更新密码
                </button>
              </form>

              <div
                className="space-y-4 rounded-2xl border p-5"
                style={{
                  borderColor: "var(--border-subtle)",
                  backgroundColor: "var(--bg-surface)",
                }}
              >
                <h2 className="text-base font-bold">管理员账号列表</h2>
                <div className="space-y-2">
                  {accounts.map((acc) => (
                    <div
                      key={acc.username}
                      className="flex items-center justify-between rounded-xl border px-3.5 py-2.5 text-sm"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    >
                      <div>
                        <span className="font-semibold">{acc.display_name}</span>
                        <span className="ml-2 text-xs" style={{ color: "var(--text-secondary)" }}>
                          @{acc.username} ({acc.role})
                        </span>
                      </div>
                      {acc.username !== user?.username && (
                        <button
                          type="button"
                          onClick={() => handleDeleteAccount(acc.username)}
                          className="rounded-md px-2 py-1 text-xs text-rose-400 hover:bg-rose-500/10"
                        >
                          删除
                        </button>
                      )}
                    </div>
                  ))}
                </div>

                <form onSubmit={handleCreateAccount} className="space-y-2.5 border-t pt-4" style={{ borderColor: "var(--border-subtle)" }}>
                  <h3 className="text-xs font-bold" style={{ color: "var(--text-secondary)" }}>
                    新增管理员
                  </h3>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="text"
                      required
                      placeholder="用户名（字母数字）"
                      value={newAdmin.username}
                      onChange={(e) =>
                        setNewAdmin({ ...newAdmin, username: e.target.value })
                      }
                      className="rounded-lg border px-3 py-1.5 text-xs"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    />
                    <input
                      type="text"
                      required
                      placeholder="姓名（如：配餐主管）"
                      value={newAdmin.display_name}
                      onChange={(e) =>
                        setNewAdmin({ ...newAdmin, display_name: e.target.value })
                      }
                      className="rounded-lg border px-3 py-1.5 text-xs"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    />
                  </div>
                  <div className="flex gap-2">
                    <input
                      type="password"
                      required
                      minLength={6}
                      placeholder="初始密码（至少 6 位）"
                      value={newAdmin.password}
                      onChange={(e) =>
                        setNewAdmin({ ...newAdmin, password: e.target.value })
                      }
                      className="flex-1 rounded-lg border px-3 py-1.5 text-xs"
                      style={{
                        borderColor: "var(--border-subtle)",
                        backgroundColor: "var(--bg-card)",
                      }}
                    />
                    <button
                      type="submit"
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                    >
                      <UserPlus className="h-3.5 w-3.5" />
                      添加
                    </button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Rule Editor Modal */}
      <RuleEditorModal
        open={editorOpen}
        onClose={() => setEditorOpen(false)}
        record={editingRecord}
        manualRule={editingManualRule}
        onSaved={() => {
          showToast("规则保存成功");
          loadRecords();
        }}
      />

      {/* Room Clear Confirmation Modal */}
      <AppDialog
        open={Boolean(clearTargetRoom)}
        onClose={() => setClearTargetRoom(null)}
        title={`确认清退房间 ${clearTargetRoom || ""}？`}
        maxWidth="460px"
        footer={
          <>
            <button
              type="button"
              autoFocus
              onClick={() => setClearTargetRoom(null)}
              className="rounded-lg border px-4 py-2 text-sm font-medium"
              style={{ borderColor: "var(--border-subtle)" }}
            >
              取消
            </button>
            <button
              type="button"
              disabled={clearing}
              onClick={handleConfirmClearRoom}
              className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-500 disabled:opacity-50"
            >
              {clearing ? "清退中..." : "确认清退（人走了）"}
            </button>
          </>
        }
      >
        <div className="space-y-3 text-sm">
          <p>
            清退后，房间 <strong>{clearTargetRoom}</strong> 的所有生效特殊用餐规则将被停用，大屏不再显示该房间；
            原有历史申请表数据保持只读不变，未来如有新人员入住该房间并提交新申请将正常恢复显示。
          </p>
          <div>
            <label className="mb-1 block text-xs font-medium" style={{ color: "var(--text-secondary)" }}>
              清退备注
            </label>
            <input
              type="text"
              value={clearRemark}
              onChange={(e) => setClearRemark(e.target.value)}
              className="w-full rounded-lg border px-3 py-2 text-sm"
              style={{
                borderColor: "var(--border-subtle)",
                backgroundColor: "var(--bg-card)",
              }}
            />
          </div>
        </div>
      </AppDialog>
    </div>
  );
}
