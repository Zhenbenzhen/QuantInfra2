/* ═══════════════════════════════════════════
   Qlib Backtest Dashboard — ECharts 驱动
   ═══════════════════════════════════════════ */
(function () {
  "use strict";

  /* ––––––– STATE ––––––– */
  let rawData = null;
  let filteredDaily = [];
  let allDaily = [];
  let selectedBenchmarks = [];
  let benchmarkData = {};
  let benchmarkCache = {};
  let benchmarkDataLoaded = false;
  let currentTheme = "dark";
  let renderPending = false;

  /* ––––––– DOM CACHE ––––––– */
  const $ = (id) => document.getElementById(id);
  const el = {};
  function cacheDom() {
    el.fileInput = $("jsonFile");
    el.loadStatus = $("loadStatus");
    el.dateRange = $("dateRange");
    el.benchmarkNotice = $("benchmarkNotice");
    el.benchmarkToggle = $("benchmarkToggle");
    el.benchmarkControl = $("benchmarkControl");
    el.benchmarkMenu = $("benchmarkMenu");
    el.benchmarkSummary = $("benchmarkSummary");
    el.themeToggle = $("themeToggle");
    el.exportCsv = $("exportCsv");
    el.exportSnapshot = $("exportSnapshot");
    el.exportConfig = $("exportConfig");
    el.startDate = $("startDate");
    el.endDate = $("endDate");
    el.kpiBody = $("kpiBody");
    el.equityChart = $("equityChart");
    el.excessChart = $("excessChart");
    el.dailyReturnChart = $("dailyReturnChart");
    el.monthlyHeatmap = $("monthlyHeatmap");
    el.rollingSharpeChart = $("rollingSharpeChart");
    el.rollingWindow = $("rollingWindow");
    el.rollingDrawdownChart = $("rollingDrawdownChart");
    el.histogramChart = $("histogramChart");
    el.contributionChart = $("contributionChart");
    el.qqChart = $("qqChart");
    el.configPanel = $("configPanel");
    el.notesPanel = $("notesPanel");
    el.smaSelect = $("smaSelect");
    el.dateModal = $("dateModal");
    el.modalTitle = $("modalTitle");
    el.modalContent = $("modalContent");
    el.modalClose = $("modalClose");
    // Query widget
    el.queryToggle = $("queryToggle");
    el.queryDate = $("queryDate");
    el.queryBtn = $("queryBtn");
    el.queryPrev = $("queryPrev");
    el.queryNext = $("queryNext");
    el.queryResult = $("queryResult");
    el.queryFloat = $("queryFloat");
    el.queryBody = $("queryBody");
  }

  /* ––––––– BENCHMARK DEFINITIONS ––––––– */
  const BENCHMARKS = [
    { label: "沪深300", code: "000300.SH", annualReturn: 0.085, volatility: 0.22 },
    { label: "中证500", code: "000905.SH", annualReturn: 0.075, volatility: 0.24 },
    { label: "创业板指", code: "399006.SZ", annualReturn: 0.10, volatility: 0.28 },
    { label: "上证指数", code: "000001.SH", annualReturn: 0.06, volatility: 0.18 },
    { label: "中证1000", code: "000852.SH", annualReturn: 0.08, volatility: 0.26 },
    { label: "中证全指", code: "000985.SH", annualReturn: 0.07, volatility: 0.20 },
    { label: "科创50", code: "000688.SH", annualReturn: 0.09, volatility: 0.30 },
    { label: "上证50", code: "000016.SH", annualReturn: 0.07, volatility: 0.19 },
    { label: "中证800", code: "000906.SH", annualReturn: 0.08, volatility: 0.21 },
    { label: "深证成指", code: "399001.SZ", annualReturn: 0.08, volatility: 0.23 },
    { label: "科创100", code: "000698.SH", annualReturn: 0.095, volatility: 0.29 },
  ];
  const BENCHMARK_COLORS = [
    "#d29922", "#58a6ff", "#db6d28", "#bc8cff",
    "#3fb950", "#56d4dd", "#f85149", "#e3b341",
    "#79c0ff", "#ffa657", "#d2a8ff",
  ];

  /* ––––––– KPI DEFINITIONS ––––––– */
  const KPI_DEFS = {
    total_return:         { label: "总收益",         fmt: "pct", group: "returns",    desc: "收益区间累计" },
    annualized_return:    { label: "年化收益",       fmt: "pct", group: "returns",    desc: "按252交易日年化" },
    excess_return:        { label: "超额收益",       fmt: "pct", group: "returns",    desc: "相对首个所选基准" },
    average_daily_return: { label: "日均收益",       fmt: "pct", group: "returns",    desc: "日收益均值" },
    best_day_return:      { label: "最大单日盈利",   fmt: "pct", group: "returns",    desc: "最佳日" },
    worst_day_return:     { label: "最大单日亏损",   fmt: "pct", group: "returns",    desc: "最差日" },
    sharpe:               { label: "Sharpe",         fmt: "num", group: "adjusted",  desc: "超额收益/波动" },
    sortino:              { label: "Sortino",        fmt: "num", group: "adjusted",  desc: "超额收益/下行波动" },
    calmar:               { label: "Calmar",         fmt: "num", group: "adjusted",  desc: "年化收益/最大回撤" },
    information_ratio:    { label: "信息比率",       fmt: "num", group: "adjusted",  desc: "主动收益/跟踪误差" },
    omega_ratio:          { label: "Omega",          fmt: "num", group: "adjusted",  desc: "收益>0概率加权" },
    alpha:                { label: "Alpha",          fmt: "pct", group: "adjusted",  desc: "CAPM年化超额" },
    beta:                 { label: "Beta",           fmt: "num", group: "adjusted",  desc: "相对基准" },
    max_drawdown:         { label: "最大回撤",       fmt: "pct", group: "risk",      desc: "峰值到谷值" },
    annualized_volatility:{ label: "年化波动率",     fmt: "pct", group: "risk",      desc: "日收益标准差年化" },
    downside_volatility:  { label: "下行波动率",     fmt: "pct", group: "risk",      desc: "负收益年化波动" },
    VaR_95:               { label: "VaR 95%",        fmt: "pct", group: "risk",      desc: "5%分位损失" },
    CVaR_95:              { label: "CVaR 95%",       fmt: "pct", group: "risk",      desc: "尾部平均损失" },
    win_rate:             { label: "胜率",           fmt: "pct", group: "trading",   desc: "正收益日占比" },
    profit_loss_ratio:    { label: "盈亏比",         fmt: "num", group: "trading",   desc: "平均盈利/平均亏损" },
    average_turnover:     { label: "日均换手",       fmt: "pct", group: "trading",   desc: "日换手均值" },
    trading_days:         { label: "交易天数",       fmt: "int", group: "trading",   desc: "区间交易日数" },
    avg_profit:           { label: "平均盈利",       fmt: "pct", group: "trading",   desc: "正收益日均值" },
    avg_loss:             { label: "平均亏损",       fmt: "pct", group: "trading",   desc: "负收益日均值" },
    skewness:             { label: "偏度",           fmt: "num", group: "distrib",   desc: "三阶矩" },
    kurtosis:             { label: "峰度",           fmt: "num", group: "distrib",   desc: "超额峰度" },
    positive_day_ratio:   { label: "正收益日占比",   fmt: "pct", group: "distrib",   desc: "净收益>0比值" },
  };
  const KPI_GROUP_META = {
    returns:  { title: "收益类" },
    adjusted: { title: "风险调整收益" },
    risk:     { title: "风险类" },
    trading:  { title: "交易类" },
    distrib:  { title: "分布统计" },
  };

  /* ––––––– ECHARTS INSTANCES ––––––– */
  const charts = {};

  function recreateCharts() {
    Object.values(charts).forEach((c) => { try { c.dispose(); } catch (e) { /* */ } });
    Object.keys(charts).forEach((k) => delete charts[k]);
  }

  function initChart(domId) {
    const dom = $(domId);
    if (!dom) return null;
    if (charts[domId] && !charts[domId].isDisposed()) return charts[domId];
    charts[domId] = echarts.init(dom, null, { renderer: "canvas" });
    return charts[domId];
  }

  /* ––––––– RENDER SCHEDULER ––––––– */
  function scheduleRender() {
    if (renderPending) return;
    renderPending = true;
    requestAnimationFrame(() => {
      renderPending = false;
      renderAllCharts();
    });
  }

  /* ––––––– FORMAT HELPERS ––––––– */
  function sn(v) { const n = Number(v); return Number.isFinite(n) ? n : null; }
  function pct(v, d) { const n = sn(v); return n !== null ? (n * 100).toFixed(d ?? 2) + "%" : "--"; }
  function pctSigned(v, d) { const n = sn(v); if (n === null) return "--"; const s = (n * 100).toFixed(d ?? 2); return (n >= 0 ? "+" : "") + s + "%"; }
  function num(v, d) { const n = sn(v); return n !== null ? n.toFixed(d ?? 2) : "--"; }
  function int(v) { const n = sn(v); return n !== null ? Math.round(n).toLocaleString("zh-CN") : "--"; }
  function fmtDate(v) { if (!v) return "--"; const d = new Date(v); return Number.isNaN(d.getTime()) ? String(v).slice(0, 10) : d.toLocaleString("zh-CN", { hour12: false }); }
  function formatDateRange(start, end) { if (!start && !end) return "日期范围未知"; return (start ? String(start).slice(0, 10) : "--") + " ~ " + (end ? String(end).slice(0, 10) : "--"); }
  function humanKey(k) { return String(k).replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()); }
  function escapeHtml(str) { return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;"); }
  function normalizeDate(v) { return String(v || "").slice(0, 10); }
  function addDays(dateStr, days) { const d = new Date(dateStr + "T00:00:00"); d.setDate(d.getDate() + days); return d.toISOString().slice(0, 10); }
  function addMonths(dateStr, months) { const d = new Date(dateStr + "T00:00:00"); d.setMonth(d.getMonth() + months); return d.toISOString().slice(0, 10); }
  function addYears(dateStr, years) { const d = new Date(dateStr + "T00:00:00"); d.setFullYear(d.getFullYear() + years); return d.toISOString().slice(0, 10); }
  function finiteNumbers(values) { return values.map(Number).filter(Number.isFinite); }
  function equityLabel(v) { const n = Number(v); if (!Number.isFinite(n)) return "--"; if (Math.abs(n) < 0.01) return n.toExponential(2); if (Math.abs(n) < 1) return n.toFixed(4); return n.toFixed(2); }
  function equityAxisRange(values) {
    const nums = finiteNumbers(values);
    if (!nums.length) return {};
    let min = Math.min(...nums);
    let max = Math.max(...nums);
    if (min === max) {
      const pad = Math.max(Math.abs(min) * 0.08, 0.000001);
      return { min: Math.max(0, min - pad), max: max + pad };
    }
    const span = max - min;
    const pad = Math.max(span * 0.12, Math.abs(max) * 0.02, 0.000001);
    return { min: Math.max(0, min - pad), max: max + pad };
  }
  function nearestTradingDay(dateStr, rows) {
    if (!dateStr || !rows.length) return null;
    const sorted = [...rows].sort((a, b) => a.date.localeCompare(b.date));
    const exact = sorted.find((r) => r.date === dateStr);
    if (exact) return { day: exact, exact: true };
    let prev = null;
    let next = null;
    for (const row of sorted) {
      if (row.date < dateStr) prev = row;
      if (row.date > dateStr) { next = row; break; }
    }
    const target = new Date(dateStr + "T00:00:00").getTime();
    const prevDiff = prev ? Math.abs(target - new Date(prev.date + "T00:00:00").getTime()) : Infinity;
    const nextDiff = next ? Math.abs(new Date(next.date + "T00:00:00").getTime() - target) : Infinity;
    const day = prevDiff <= nextDiff ? prev : next;
    return day ? { day, exact: false } : null;
  }
  function moveQueryDate(step) {
    if (!allDaily.length || !el.queryDate.value) return;
    const sorted = [...allDaily].sort((a, b) => a.date.localeCompare(b.date));
    const current = nearestTradingDay(el.queryDate.value, sorted);
    if (!current) return;
    const idx = sorted.findIndex((r) => r.date === current.day.date);
    const nextIdx = Math.min(sorted.length - 1, Math.max(0, idx + step));
    el.queryDate.value = sorted[nextIdx].date;
    queryDate();
  }

  /* ––––––– COMPUTE KPIS ––––––– */
  function computeKPI(daily) {
    const n = daily.length;
    if (!n) return {};
    const netReturns = daily.map((r) => sn(r.netReturn ?? r.net_return) || 0);
    const eq = daily.map((r) => sn(r.equity) ?? 1);
    const turnovers = daily.map((r) => sn(r.turnover) || 0);
    const totalReturn = eq[n - 1] / eq[0] - 1;
    const annRet = Math.pow(1 + totalReturn, 252 / n) - 1;
    const meanRet = netReturns.reduce((a, b) => a + b, 0) / n;
    const variance = netReturns.reduce((a, b) => a + (b - meanRet) ** 2, 0) / (n - 1);
    const std = Math.sqrt(variance);
    const annVol = std * Math.sqrt(252);
    const rf = 0.03;
    const sharpe = annVol > 0 ? (annRet - rf) / annVol : 0;
    const negReturns = netReturns.filter((r) => r < 0);
    const downVar = negReturns.length > 1 ? negReturns.reduce((a, b) => a + (b - meanRet) ** 2, 0) / (negReturns.length - 1) : variance;
    const downVol = Math.sqrt(downVar) * Math.sqrt(252);
    const sortino = downVol > 0 ? (annRet - rf) / downVol : 0;
    const maxDD = computeMaxDD(eq);
    const calmar = maxDD !== 0 ? annRet / Math.abs(maxDD) : 0;
    const winners = netReturns.filter((r) => r > 0);
    const losers = netReturns.filter((r) => r < 0);
    const winRate = n > 0 ? winners.length / n : 0;
    const avgProfit = winners.length > 0 ? winners.reduce((a, b) => a + b, 0) / winners.length : 0;
    const avgLoss = losers.length > 0 ? Math.abs(losers.reduce((a, b) => a + b, 0) / losers.length) : 0;
    const plRatio = avgLoss > 0 ? avgProfit / avgLoss : 0;
    const avgTurnover = turnovers.reduce((a, b) => a + b, 0) / n;
    const sorted = [...netReturns].sort((a, b) => a - b);
    const var95 = sorted[Math.max(0, Math.floor(n * 0.05))];
    const cvarIdx = Math.max(0, Math.floor(n * 0.05));
    const cvar95 = cvarIdx > 0 ? sorted.slice(0, cvarIdx).reduce((a, b) => a + b, 0) / cvarIdx : var95;
    const excessRet = netReturns.map((r) => r - meanRet);
    const skew = n > 2 ? (n / ((n - 1) * (n - 2))) * excessRet.reduce((a, b) => a + b ** 3, 0) / (variance ** 1.5) : 0;
    const kurt = n > 3 ? (n * (n + 1) / ((n - 1) * (n - 2) * (n - 3))) * excessRet.reduce((a, b) => a + b ** 4, 0) / (variance ** 2) - (3 * (n - 1) ** 2) / ((n - 2) * (n - 3)) : 0;
    const sumPos = winners.reduce((a, b) => a + b, 0);
    const sumNeg = Math.abs(losers.reduce((a, b) => a + b, 0));
    const omega = sumNeg > 0 ? sumPos / sumNeg : 0;
    return {
      total_return: totalReturn, annualized_return: annRet, excess_return: null,
      average_daily_return: meanRet, best_day_return: Math.max(...netReturns), worst_day_return: Math.min(...netReturns),
      sharpe, sortino, calmar, information_ratio: null, omega_ratio: omega,
      alpha: null, beta: null, max_drawdown: maxDD, annualized_volatility: annVol,
      downside_volatility: downVol, VaR_95: var95, CVaR_95: cvar95, win_rate: winRate,
      profit_loss_ratio: plRatio, average_turnover: avgTurnover, trading_days: n,
      avg_profit: avgProfit, avg_loss: avgLoss, skewness: skew, kurtosis: kurt,
      positive_day_ratio: winRate,
    };
  }

  function computeMaxDD(equity) {
    let peak = equity[0], maxDD = 0;
    for (let i = 1; i < equity.length; i++) {
      if (equity[i] > peak) peak = equity[i];
      const dd = (equity[i] - peak) / peak;
      if (dd < maxDD) maxDD = dd;
    }
    return maxDD;
  }

  /* ––––––– BENCHMARK DATA ––––––– */
  function generateBenchmarkSeries(bm, dates) {
    const firstDate = dates[0]?.date || "";
    const lastDate = dates[dates.length - 1]?.date || "";
    const key = bm.code + "|" + firstDate + "|" + lastDate + "|" + dates.length;
    if (benchmarkData[key]) return benchmarkData[key];
    const n = dates.length;
    let equity = 1;
    const series = [];
    const cached = benchmarkCache[key];
    if (cached && Array.isArray(cached) && cached.length > 0) {
      const returnMap = {};
      for (let i = 0; i < cached.length; i++) returnMap[cached[i].date] = cached[i].return;
      for (let i = 0; i < n; i++) {
        const ret = returnMap[dates[i].date] ?? 0;
        equity *= 1 + ret;
        series.push({ date: dates[i].date, return: ret, equity });
      }
      benchmarkData[key] = series;
      return series;
    }
    console.warn("No real data for", key, "— using synthetic");
    const dailyRet = bm.annualReturn / 252;
    const dailyVol = bm.volatility / Math.sqrt(252);
    for (let i = 0; i < n; i++) {
      const noise = (Math.random() - 0.5) * 2 * dailyVol;
      const ret = dailyRet + noise;
      equity *= 1 + ret;
      series.push({ date: dates[i].date, return: ret, equity });
    }
    benchmarkData[key] = series;
    return series;
  }

  function computeAlphaBeta(stratReturns, benchReturns, rf) {
    const n = Math.min(stratReturns.length, benchReturns.length);
    if (n < 2) return { alpha: 0, beta: 0, ir: 0 };
    const sr = stratReturns.slice(0, n);
    const br = benchReturns.slice(0, n);
    const meanS = sr.reduce((a, b) => a + b, 0) / n;
    const meanB = br.reduce((a, b) => a + b, 0) / n;
    let cov = 0, varB = 0;
    for (let i = 0; i < n; i++) { cov += (sr[i] - meanS) * (br[i] - meanB); varB += (br[i] - meanB) ** 2; }
    const beta = varB > 0 ? cov / varB : 0;
    const alphaDaily = meanS - (rf / 252) - beta * (meanB - rf / 252);
    const alpha = Math.pow(1 + alphaDaily, 252) - 1;
    const trackingError = Math.sqrt(sr.reduce((a, b, i) => a + ((b - meanS) - (br[i] - meanB)) ** 2, 0) / (n - 1)) * Math.sqrt(252);
    const ir = trackingError > 0 ? (meanS - meanB) / trackingError * Math.sqrt(252) : 0;
    return { alpha, beta, ir };
  }

  /* ––––––– DATA LOADING ––––––– */
  function loadDemoData() {
    setStatus("正在准备演示数据...", "neutral");
    fetch("lgbm_backtest_summary.json")
      .then((r) => r.json())
      .then((data) => { setStatus("已加载演示数据。", "success"); processData(data); })
      .catch(() => {
        fetch("../artifacts/lgbm_backtest_summary.json")
          .then((r) => r.json())
          .then((data) => { setStatus("已加载演示数据。", "success"); processData(data); })
          .catch(() => { setStatus("请上传JSON文件。", "error"); });
      });
  }

  function loadBenchmarkData() {
    fetch("benchmark_data.json")
      .then((r) => r.json())
      .then((data) => { benchmarkCache = data || {}; benchmarkDataLoaded = true; benchmarkData = {}; updateBenchmarkNotice(); if (rawData) scheduleRender(); })
      .catch(() => {
        fetch("../artifacts/benchmark_data.json")
          .then((r) => r.json())
          .then((data) => { benchmarkCache = data || {}; benchmarkDataLoaded = true; benchmarkData = {}; updateBenchmarkNotice(); if (rawData) scheduleRender(); })
          .catch(() => { console.warn("benchmark_data.json not found"); });
      });
  }

  /* ––––––– BIND EVENTS ––––––– */
  function bindEvents() {
    el.fileInput.addEventListener("change", (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => { try { processData(JSON.parse(reader.result)); setStatus("已加载: " + file.name, "success"); } catch (err) { setStatus("JSON 解析失败", "error"); } };
      reader.onerror = () => setStatus("文件读取失败", "error");
      reader.readAsText(file, "utf-8");
    });

    el.benchmarkToggle.addEventListener("click", (e) => {
      e.stopPropagation();
      const isHidden = el.benchmarkMenu.classList.toggle("hidden");
      el.benchmarkToggle.setAttribute("aria-expanded", String(!isHidden));
    });

    el.startDate.addEventListener("change", applyDateFilter);
    el.endDate.addEventListener("change", applyDateFilter);

    document.querySelectorAll("[data-range]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const range = btn.dataset.range;
        if (!allDaily.length) return;
        const dates = allDaily.map((r) => r.date).sort();
        const end = dates[dates.length - 1];
        let start;
        switch (range) {
          case "all": start = dates[0]; break;
          case "1y": start = addYears(end, -1); break;
          case "6m": start = addMonths(end, -6); break;
          case "3m": start = addMonths(end, -3); break;
          case "60d": start = addDays(end, -60); break;
          default: start = dates[0];
        }
        el.startDate.value = start > end ? dates[0] : start;
        el.endDate.value = end;
        applyDateFilter();
      });
    });

    el.smaSelect.addEventListener("change", scheduleRender);
    el.rollingWindow?.addEventListener("change", scheduleRender);

    el.modalClose.addEventListener("click", () => el.dateModal.classList.add("hidden"));
    el.dateModal.addEventListener("click", (e) => { if (e.target === el.dateModal) el.dateModal.classList.add("hidden"); });

    el.themeToggle.addEventListener("click", () => {
      currentTheme = currentTheme === "dark" ? "light" : "dark";
      document.body.setAttribute("data-theme", currentTheme);
      el.themeToggle.textContent = currentTheme === "dark" ? "浅色" : "深色";
      recreateCharts();
      scheduleRender();
    });

    el.exportCsv.addEventListener("click", exportCSV);
    el.exportConfig.addEventListener("click", exportConfigJSON);
    el.exportSnapshot.addEventListener("click", exportSnapshot);

    // Date query widget
    el.queryToggle.addEventListener("click", () => {
      const hidden = el.queryBody.classList.toggle("hidden");
      el.queryToggle.textContent = hidden ? "\u{1F50D}" : "\u00D7";
    });
    el.queryBtn.addEventListener("click", queryDate);
    el.queryPrev?.addEventListener("click", () => moveQueryDate(-1));
    el.queryNext?.addEventListener("click", () => moveQueryDate(1));
    el.queryDate.addEventListener("keydown", (e) => { if (e.key === "Enter") queryDate(); });
    // Click on chart points opens date query
    // (handled per-chart in render functions)

    document.addEventListener("click", (e) => {
      if (!el.benchmarkControl.contains(e.target)) {
        el.benchmarkMenu.classList.add("hidden");
        el.benchmarkToggle.setAttribute("aria-expanded", "false");
      }
    });

    // Panel toggle
    document.addEventListener("click", (e) => {
      const toggle = e.target.closest(".panel-toggle");
      if (!toggle) return;
      const target = $(toggle.dataset.collapseTarget);
      if (!target) return;
      const isCollapsed = target.classList.toggle("collapsed");
      toggle.textContent = isCollapsed ? "展开" : "折叠";
    });

    // Init: collapse KPI by default
    el.kpiBody.classList.add("collapsed");
  }

  /* ––––––– PROCESS DATA ––––––– */
  function processData(data) {
    rawData = data;
    allDaily = (data.daily_returns || []).map((r) => ({
      date: normalizeDate(r.date),
      grossReturn: sn(r.gross_return) || 0,
      netReturn: sn(r.net_return) || 0,
      equity: sn(r.equity) ?? 1,
      drawdown: sn(r.drawdown) || 0,
      turnover: sn(r.turnover) || 0,
      holdings: sn(r.holdings) || 0,
      holdingsSymbols: r.holdings_symbols || "",
    })).sort((a, b) => a.date.localeCompare(b.date));
    const minDate = allDaily[0]?.date;
    const maxDate = allDaily[allDaily.length - 1]?.date;
    if (minDate && maxDate) {
      el.startDate.min = minDate;
      el.startDate.max = maxDate;
      el.endDate.min = minDate;
      el.endDate.max = maxDate;
      el.queryDate.min = minDate;
      el.queryDate.max = maxDate;
      el.startDate.value = minDate;
      el.endDate.value = maxDate;
      el.queryDate.value = maxDate;
    }
    el.dateRange.textContent = formatDateRange(data.metrics?.start, data.metrics?.end);
    updateBenchmarkNotice();
    initBenchmarkMenu();
    applyDateFilter();
  }

  /* ––––––– BENCHMARK UI ––––––– */
  function updateBenchmarkNotice() {
    const hasCache = benchmarkDataLoaded && Object.keys(benchmarkCache).length > 0;
    el.benchmarkNotice.textContent = hasCache ? "" : "未设置基准";
    el.benchmarkNotice.style.display = hasCache ? "none" : "inline-flex";
  }

  function initBenchmarkMenu() {
    el.benchmarkMenu.innerHTML = "";
    BENCHMARKS.forEach((bm, i) => {
      const label = document.createElement("label");
      const cb = document.createElement("input");
      cb.type = "checkbox"; cb.value = bm.code; cb.dataset.index = i;
      cb.checked = selectedBenchmarks.some((b) => b.code === bm.code);
      cb.addEventListener("change", (e) => {
        if (e.target.checked) {
          if (!selectedBenchmarks.some((b) => b.code === bm.code)) selectedBenchmarks.push({ ...bm });
        } else {
          selectedBenchmarks = selectedBenchmarks.filter((b) => b.code !== bm.code);
        }
        updateBenchmarkSummary();
        scheduleRender();
      });
      const span = document.createElement("span"); span.textContent = bm.label;
      const codeSpan = document.createElement("small"); codeSpan.textContent = " " + bm.code;
      label.appendChild(cb); label.appendChild(span); label.appendChild(codeSpan);
      el.benchmarkMenu.appendChild(label);
    });
  }

  function updateBenchmarkSummary() {
    if (selectedBenchmarks.length === 0) el.benchmarkSummary.textContent = "未设置基准";
    else if (selectedBenchmarks.length <= 3) el.benchmarkSummary.textContent = selectedBenchmarks.map((b) => b.label).join(", ");
    else el.benchmarkSummary.textContent = selectedBenchmarks.length + " 个基准";
  }

  /* ––––––– DATE FILTER ––––––– */
  function applyDateFilter() {
    let startVal = el.startDate.value;
    let endVal = el.endDate.value;
    if (startVal && endVal && startVal > endVal) {
      [startVal, endVal] = [endVal, startVal];
      el.startDate.value = startVal;
      el.endDate.value = endVal;
    }
    const nextDaily = allDaily.filter((r) => {
      if (startVal && r.date < startVal) return false;
      if (endVal && r.date > endVal) return false;
      return true;
    });
    filteredDaily = nextDaily;
    if (filteredDaily.length) setStatus("已筛选 " + filteredDaily.length + " 个交易日。", "success");
    else setStatus("当前日期范围无交易数据，请调整筛选条件。", "error");
    benchmarkData = {};
    initBenchmarkMenu();
    updateBenchmarkSummary();
    scheduleRender();
  }

  /* ––––––– DATE QUERY ––––––– */
  function queryDate() {
    const dateStr = el.queryDate.value;
    if (!dateStr) { el.queryResult.innerHTML = '<div class="qr-empty">请选择日期</div>'; return; }
    const result = nearestTradingDay(dateStr, allDaily);
    if (!result) { el.queryResult.innerHTML = '<div class="qr-empty">该日期无数据</div>'; return; }
    const day = result.day;
    const inCurrentFilter = filteredDaily.some((r) => r.date === day.date);
    const benchmarkRows = inCurrentFilter ? filteredDaily : allDaily;
    let html = "";
    if (!result.exact) html += '<div class="qr-empty">非交易日，已显示最近交易日：' + escapeHtml(day.date) + '</div>';
    if (!inCurrentFilter) html += '<div class="qr-empty">该日期不在当前筛选区间内</div>';
    html += '<div class="qr-row"><span class="qr-label">交易日</span><span class="qr-val">' + escapeHtml(day.date) + '</span></div>';
    html += '<div class="qr-row"><span class="qr-label">净收益</span><span class="qr-val">' + pct(day.netReturn, 4) + '</span></div>';
    html += '<div class="qr-row"><span class="qr-label">毛收益</span><span class="qr-val">' + pct(day.grossReturn, 4) + '</span></div>';
    html += '<div class="qr-row"><span class="qr-label">净值</span><span class="qr-val">' + num(day.equity, 6) + '</span></div>';
    html += '<div class="qr-row"><span class="qr-label">回撤</span><span class="qr-val">' + pct(day.drawdown, 4) + '</span></div>';
    html += '<div class="qr-row"><span class="qr-label">换手率</span><span class="qr-val">' + pct(day.turnover, 4) + '</span></div>';
    html += '<div class="qr-row"><span class="qr-label">持仓数</span><span class="qr-val">' + int(day.holdings) + '</span></div>';
    if (day.holdingsSymbols) {
      html += '<div class="qr-row" style="flex-direction:column;gap:0.15rem;"><span class="qr-label">持仓代码</span><span class="qr-val" style="font-size:0.7rem;word-break:break-all;font-weight:400;">' + escapeHtml(day.holdingsSymbols) + '</span></div>';
    }
    // Add benchmark returns on this date
    if (selectedBenchmarks.length > 0) {
      selectedBenchmarks.forEach((bm) => {
        const bmS = generateBenchmarkSeries(bm, benchmarkRows);
        const match = bmS.find((b) => b.date === day.date);
        if (match) {
          html += '<div class="qr-row"><span class="qr-label">' + bm.label + '收益</span><span class="qr-val">' + pct(match.return, 4) + '</span></div>';
        }
      });
    }
    el.queryResult.innerHTML = html;
    // Expand query if collapsed
    el.queryBody.classList.remove("hidden");
    el.queryToggle.textContent = "\u00D7";
  }

  /* ––––––– KPI RENDERING ––––––– */
  function renderKPI(daily) {
    const kpi = computeKPI(daily);
    const metrics = rawData?.metrics || {};
    // Override with JSON metrics
    Object.entries(metrics).forEach(([k, v]) => { if (v != null && kpi[k] !== undefined) kpi[k] = sn(v); });

    if (selectedBenchmarks.length > 0 && daily.length > 0) {
      const bmSeries = generateBenchmarkSeries(selectedBenchmarks[0], daily);
      const bmReturns = bmSeries.map((b) => b.return);
      const stratReturns = daily.map((r) => r.netReturn);
      const excess = stratReturns.map((s, i) => s - (bmReturns[i] || 0));
      kpi.excess_return = (1 + excess.reduce((a, b) => a + b, 0)) - 1;
      const ab = computeAlphaBeta(stratReturns, bmReturns, 0.03);
      kpi.alpha = ab.alpha; kpi.beta = ab.beta; kpi.information_ratio = ab.ir;
    } else {
      kpi.excess_return = null; kpi.alpha = null; kpi.beta = null; kpi.information_ratio = null;
    }

    el.kpiBody.innerHTML = "";
    const groups = {};
    Object.entries(KPI_DEFS).forEach(([key, def]) => {
      const val = kpi[key];
      if (val == null) return;
      if (!groups[def.group]) groups[def.group] = { meta: KPI_GROUP_META[def.group], items: [] };
      groups[def.group].items.push({ key, def, val });
    });

    Object.entries(groups).forEach(([gid, g]) => {
      const section = document.createElement("div");
      section.style.marginBottom = "0.5rem";
      const header = document.createElement("div");
      header.style.cssText = "font-size:0.7rem;font-weight:600;color:var(--gold);text-transform:uppercase;letter-spacing:0.06em;margin-bottom:0.3rem;";
      header.textContent = g.meta?.title || gid;
      section.appendChild(header);
      const row = document.createElement("div");
      row.className = "kpi-grid";
      g.items.forEach((item) => {
        const card = document.createElement("div");
        const isPos = item.val > 0.0001;
        const isNeg = item.val < -0.0001;
        const isMissing = item.val == null;
        card.className = "kpi-card" + (isPos ? " positive" : isNeg ? " negative" : isMissing ? " missing" : " neutral");
        let valStr = isMissing ? "需选择基准" : item.def.fmt === "pct" ? pct(item.val) : item.def.fmt === "int" ? int(item.val) : num(item.val, 2);
        const valEl = document.createElement("strong");
        valEl.textContent = valStr;
        const labelEl = document.createElement("span");
        labelEl.textContent = item.def.label;
        card.appendChild(valEl);
        card.appendChild(labelEl);
        row.appendChild(card);
      });
      section.appendChild(row);
      el.kpiBody.appendChild(section);
    });
  }

  /* ––––––– ECHARTS HELPERS ––––––– */
  function makeTooltip() {
    return { trigger: "axis", backgroundColor: "rgba(22,27,34,0.92)", borderColor: "rgba(139,148,158,0.2)", textStyle: { color: "#e6edf3", fontSize: 12 } };
  }

  function commonAxis() {
    return {
      axisLine: { lineStyle: { color: "rgba(139,148,158,0.18)" } },
      splitLine: { lineStyle: { color: "rgba(139,148,158,0.06)" } },
      axisLabel: { color: "#8b949e" },
    };
  }

  function formatAxisDate(value) {
    const s = normalizeDate(value);
    return s.length === 10 ? s.slice(5) : s;
  }

  function dateAxis(dates) {
    return {
      type: "category",
      data: dates,
      ...commonAxis(),
      axisLabel: {
        ...commonAxis().axisLabel,
        rotate: 45,
        fontSize: 10,
        hideOverlap: true,
        interval: "auto",
        formatter: formatAxisDate,
        margin: 12,
      },
      axisTick: { alignWithLabel: true },
    };
  }

  /* ––––––– CHART: EQUITY ––––––– */
  function renderEquityChart(daily) {
    const chart = initChart("equityChart");
    if (!chart || !daily.length) return;
    const dates = daily.map((r) => r.date);
    const eq = daily.map((r) => sn(r.equity) ?? 1);
    const equityAxisValues = [...eq];
    const dd = daily.map((r) => (r.drawdown || 0) * 100);
    const series = [
      {
        name: "策略净值", type: "line", data: eq, smooth: true, symbol: "none",
        lineStyle: { width: 2, color: "#3fb950" }, z: 2,
      },
    ];
    selectedBenchmarks.forEach((bm, idx) => {
      const bmS = generateBenchmarkSeries(bm, daily);
      const bmEq = bmS.map((b) => b.equity);
      equityAxisValues.push(...bmEq);
      const color = BENCHMARK_COLORS[idx % BENCHMARK_COLORS.length];
      series.push({
        name: bm.label, type: "line", data: bmEq, smooth: true, symbol: "none",
        lineStyle: { width: 1.5, color, type: "dashed" }, z: 1,
      });
    });
    series.push({
      name: "回撤%", type: "bar", data: dd, yAxisIndex: 1,
      itemStyle: { color: "rgba(248,81,73,0.25)" }, barWidth: "60%", z: 0,
    });
    const equityRange = equityAxisRange(equityAxisValues);
    chart.off("click");
    chart.setOption({
      tooltip: makeTooltip(),
      legend: { data: ["策略净值", ...selectedBenchmarks.map((b) => b.label)], textStyle: { color: "#8b949e" }, top: 0, right: 0 },
      grid: { left: 56, right: 16, top: 36, bottom: 52, containLabel: true },
      xAxis: dateAxis(dates),
      yAxis: [
        { type: "value", name: "净值", ...commonAxis(), ...equityRange, scale: true, axisLabel: { ...commonAxis().axisLabel, formatter: equityLabel } },
        { type: "value", name: "回撤%", ...commonAxis(), min: (Math.min(...dd) || -10) * 1.2, max: 2, splitLine: { show: false } },
      ],
      dataZoom: [{ type: "inside", start: 0, end: 100 }],
      series,
    });
    chart.on("click", (params) => { el.queryDate.value = dates[params.dataIndex]; queryDate(); });
  }

  /* ––––––– CHART: EXCESS RETURN ––––––– */
  function renderExcessChart(daily) {
    const chart = initChart("excessChart");
    if (!chart || !daily.length) return;
    const dates = daily.map((r) => r.date);
    const series = [];
    selectedBenchmarks.forEach((bm, idx) => {
      const bmS = generateBenchmarkSeries(bm, daily);
      let excessEq = 1;
      const excessData = daily.map((r, i) => {
        const stratRet = r.netReturn;
        const benchRet = bmS[i]?.return || 0;
        excessEq *= (1 + stratRet) / (1 + benchRet);
        return excessEq;
      });
      const color = BENCHMARK_COLORS[idx % BENCHMARK_COLORS.length];
      series.push({
        name: "超额: " + bm.label, type: "line", data: excessData,
        smooth: true, symbol: "none", lineStyle: { width: 2, color },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: color + "33" }, { offset: 1, color: color + "08" }]) },
      });
    });
    chart.off("click");
    if (!series.length) {
      chart.setOption({
        title: { text: "请选择基准以显示超额收益", textStyle: { color: "#6e7681", fontSize: 13 }, left: "center", top: "center" },
        xAxis: { show: false }, yAxis: { show: false },
      });
      return;
    }
    chart.setOption({
      tooltip: makeTooltip(),
      legend: { data: series.map((s) => s.name), textStyle: { color: "#8b949e" }, top: 0 },
      grid: { left: 56, right: 16, top: 36, bottom: 52, containLabel: true },
      xAxis: dateAxis(dates),
      yAxis: { type: "value", name: "超额净值", ...commonAxis() },
      dataZoom: [{ type: "inside" }],
      series,
    });
    chart.on("click", (params) => { el.queryDate.value = dates[params.dataIndex]; queryDate(); });
  }

  /* ––––––– CHART: DAILY RETURN ––––––– */
  function renderDailyReturnChart(daily) {
    const chart = initChart("dailyReturnChart");
    if (!chart || !daily.length) return;
    const dates = daily.map((r) => r.date);
    const netRets = daily.map((r) => (r.netReturn || 0) * 100);
    const turnovers = daily.map((r) => (r.turnover || 0) * 100);
    const windowSize = parseInt(el.smaSelect?.value || "5", 10);
    const sma = [];
    for (let i = 0; i < netRets.length; i++) {
      const start = Math.max(0, i - windowSize + 1);
      const slice = netRets.slice(start, i + 1);
      sma.push(slice.reduce((a, b) => a + b, 0) / slice.length);
    }
    const barColors = netRets.map((v) => v >= 0 ? "rgba(63,185,80,0.65)" : "rgba(248,81,73,0.65)");
    const dailySeries = [
      { name: "日收益%", type: "bar", data: netRets, itemStyle: { color: (p) => barColors[p.dataIndex] }, barWidth: "50%", z: 3 },
      { name: "SMA" + windowSize, type: "line", data: sma, smooth: true, symbol: "none", lineStyle: { width: 1.5, color: "#d29922" }, z: 2 },
      { name: "仓位%", type: "line", data: turnovers, smooth: true, symbol: "none", lineStyle: { width: 1, color: "rgba(88,166,255,0.5)", type: "dotted" }, yAxisIndex: 1, z: 0 },
    ];
    selectedBenchmarks.forEach((bm, idx) => {
      const bmS = generateBenchmarkSeries(bm, daily);
      const bmRets = bmS.map((b) => (b.return || 0) * 100);
      const color = BENCHMARK_COLORS[idx % BENCHMARK_COLORS.length];
      dailySeries.push({
        name: bm.label + "收益", type: "line", data: bmRets, smooth: true, symbol: "none",
        lineStyle: { width: 1, color, type: "dashed" }, z: 1,
      });
    });
    chart.off("click");
    chart.setOption({
      tooltip: makeTooltip(),
      legend: { data: ["日收益%", "SMA" + windowSize, "仓位%", ...selectedBenchmarks.map((b) => b.label + "收益")], textStyle: { color: "#8b949e" }, top: 0 },
      grid: { left: 56, right: 16, top: 36, bottom: 52, containLabel: true },
      xAxis: dateAxis(dates),
      yAxis: [
        { type: "value", name: "收益%", ...commonAxis() },
        { type: "value", name: "仓位%", ...commonAxis(), splitLine: { show: false } },
      ],
      dataZoom: [{ type: "inside" }],
      series: dailySeries,
    });
    chart.on("click", (params) => { el.queryDate.value = dates[params.dataIndex]; queryDate(); });
  }

  /* ––––––– CHART: MONTHLY HEATMAP ––––––– */
  function renderMonthlyHeatmap(data) {
    const chart = initChart("monthlyHeatmap");
    if (!chart) return;
    const monthly = Array.isArray(data.monthly_returns) ? data.monthly_returns : [];
    if (!monthly.length) {
      chart.setOption({ title: { text: "暂无月度收益数据", textStyle: { color: "#6e7681", fontSize: 13 }, left: "center", top: "center" } });
      return;
    }
    const years = [...new Set(monthly.map((m) => m.year || String(m.month).slice(0, 4)))].sort();
    const months = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
    const map = {};
    monthly.forEach((m) => {
      const monthKey = m.monthIndex != null ? String(m.monthIndex).padStart(2, "0") : String(m.month).slice(5, 7);
      map[(m.year || String(m.month).slice(0, 4)) + "-" + monthKey] = m.return;
    });
    const data3d = [];
    let maxAbs = 0;
    years.forEach((y, yi) => {
      months.forEach((m, mi) => {
        const v = map[y + "-" + String(m).padStart(2, "0")];
        const val = v != null ? v * 100 : null;
        if (val != null && Math.abs(val) > maxAbs) maxAbs = Math.abs(val);
        data3d.push([mi, yi, val]);
      });
    });
    if (maxAbs === 0) maxAbs = 1;
    chart.off("click");
    chart.setOption({
      tooltip: { formatter: (p) => { const v = p.data[2]; return (v != null ? v.toFixed(2) + "%" : "--"); } },
      grid: { left: 56, right: 56, top: 10, bottom: 20 },
      xAxis: { type: "category", data: ["1月","2月","3月","4月","5月","6月","7月","8月","9月","10月","11月","12月"], splitArea: { show: true }, axisLabel: { color: "#8b949e" }, axisLine: { show: false } },
      yAxis: { type: "category", data: [...years].reverse(), splitArea: { show: true }, axisLabel: { color: "#8b949e" }, axisLine: { show: false } },
      visualMap: { min: -maxAbs, max: maxAbs, inRange: { color: ["#f85149", "#161b22", "#3fb950"] }, calculable: true, orient: "horizontal", left: "center", bottom: 0, textStyle: { color: "#8b949e" } },
      series: [{
        type: "heatmap", data: data3d,
        label: { show: true, color: "#e6edf3", fontSize: 10, formatter: (p) => { const v = p.data[2]; return v != null ? v.toFixed(1) + "%" : ""; } },
        emphasis: { itemStyle: { shadowBlur: 8, shadowColor: "rgba(0,0,0,0.4)" } },
      }],
    });
    chart.on("click", (params) => {
      const yi = params.data[1];
      const mi = params.data[0];
      const year = [...years].reverse()[yi];
      const month = String(mi + 1).padStart(2, "0");
      const day = year + "-" + month + "-01";
      el.queryDate.value = day;
      queryDate();
    });
  }

  /* ––––––– CHART: ROLLING SHARPE ––––––– */
  function rollingSharpeFromReturns(returns, windowSize) {
    const result = [];
    for (let i = windowSize; i <= returns.length; i++) {
      const slice = returns.slice(i - windowSize, i);
      const mean = slice.reduce((a, b) => a + b, 0) / slice.length;
      const std = Math.sqrt(slice.reduce((a, b) => a + (b - mean) ** 2, 0) / (slice.length - 1));
      const annR = Math.pow(1 + mean, 252) - 1;
      const annS = std * Math.sqrt(252);
      result.push(annS > 0 ? (annR - 0.03) / annS : 0);
    }
    return result;
  }

  function renderRollingSharpe(daily) {
    const chart = initChart("rollingSharpeChart");
    if (!chart || daily.length < 10) return;
    const windowSize = parseInt(el.rollingWindow?.value || "20", 10);
    const dates = daily.map((r) => r.date);
    const netRets = daily.map((r) => r.netReturn || 0);
    const labelDates = dates.slice(windowSize);
    const series = [{
      name: "滚动Sharpe", type: "line", data: rollingSharpeFromReturns(netRets, windowSize),
      smooth: true, symbol: "none", lineStyle: { width: 2, color: "#58a6ff" },
      areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: "rgba(88,166,255,0.2)" }, { offset: 1, color: "rgba(88,166,255,0.02)" }]) },
      markLine: { data: [{ yAxis: 0 }], lineStyle: { color: "rgba(248,81,73,0.4)", type: "dashed" } },
    }];
    selectedBenchmarks.forEach((bm, idx) => {
      const bmS = generateBenchmarkSeries(bm, daily);
      const bmRets = bmS.map((b) => b.return || 0);
      const color = BENCHMARK_COLORS[idx % BENCHMARK_COLORS.length];
      series.push({
        name: bm.label + "Sharpe", type: "line", data: rollingSharpeFromReturns(bmRets, windowSize),
        smooth: true, symbol: "none", lineStyle: { width: 1, color, type: "dashed" },
      });
    });
    chart.setOption({
      tooltip: makeTooltip(),
      legend: { data: series.map((s) => s.name), textStyle: { color: "#8b949e" }, top: 0 },
      grid: { left: 56, right: 16, top: 36, bottom: 52, containLabel: true },
      xAxis: dateAxis(labelDates),
      yAxis: { type: "value", name: "Sharpe", ...commonAxis() },
      dataZoom: [{ type: "inside" }],
      series,
    });
  }

  /* ––––––– CHART: ROLLING DRAWDOWN ––––––– */
  function renderRollingDrawdown(daily) {
    const chart = initChart("rollingDrawdownChart");
    if (!chart || daily.length < 20) return;
    const windowSize = 20;
    const dates = daily.map((r) => r.date);
    const eq = daily.map((r) => r.equity);
    const rollingDD = [];
    for (let i = windowSize; i <= eq.length; i++) {
      const slice = eq.slice(i - windowSize, i);
      const peak = Math.max(...slice);
      const trough = Math.min(...slice);
      rollingDD.push(((trough - peak) / peak) * 100);
    }
    chart.setOption({
      tooltip: makeTooltip(),
      grid: { left: 56, right: 16, top: 16, bottom: 52, containLabel: true },
      xAxis: dateAxis(dates.slice(windowSize)),
      yAxis: { type: "value", name: "回撤%", ...commonAxis() },
      dataZoom: [{ type: "inside" }],
      series: [{
        name: "滚动最大回撤", type: "line", data: rollingDD,
        smooth: true, symbol: "none", lineStyle: { width: 2, color: "#f85149" },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: "rgba(248,81,73,0.2)" }, { offset: 1, color: "rgba(248,81,73,0.02)" }]) },
      }],
    });
  }

  /* ––––––– CHART: HISTOGRAM ––––––– */
  function renderHistogram(daily) {
    const chart = initChart("histogramChart");
    if (!chart || !daily.length) return;
    const rets = daily.map((r) => (r.netReturn || 0) * 100);
    const minR = Math.min(...rets);
    const maxR = Math.max(...rets);
    const bins = 30;
    const binWidth = (maxR - minR) / bins || 0.01;
    const hist = new Array(bins).fill(0);
    rets.forEach((r) => {
      const idx = Math.min(bins - 1, Math.max(0, Math.floor((r - minR) / binWidth)));
      hist[idx]++;
    });
    const labels = hist.map((_, i) => (minR + i * binWidth).toFixed(2) + "%");
    chart.setOption({
      tooltip: makeTooltip(),
      grid: { left: 48, right: 12, top: 12, bottom: 24 },
      xAxis: { type: "category", data: labels, ...commonAxis(), axisLabel: { rotate: 45, fontSize: 9 } },
      yAxis: { type: "value", name: "频次", ...commonAxis() },
      series: [{
        type: "bar", data: hist, barWidth: "85%",
        itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: "#3fb950" }, { offset: 0.5, color: "#58a6ff" }, { offset: 1, color: "#f85149" }]) },
      }],
    });
  }

  /* ––––––– CHART: QQ PLOT ––––––– */
  function renderQQ(daily) {
    const chart = initChart("qqChart");
    if (!chart || daily.length < 4) return;
    const rets = daily.map((r) => r.netReturn || 0).sort((a, b) => a - b);
    const n = rets.length;
    const theoretical = [];
    for (let i = 0; i < n; i++) {
      const pp = (i + 0.5) / n;
      theoretical.push(jStatNormalInv(pp));
    }
    const mean = rets.reduce((a, b) => a + b, 0) / n;
    const std = Math.sqrt(rets.reduce((a, b) => a + (b - mean) ** 2, 0) / (n - 1));
    const theoreticalScaled = theoretical.map((t) => mean + t * std);
    const minX = Math.min(...theoreticalScaled);
    const maxX = Math.max(...theoreticalScaled);
    const refLine = [[minX, minX], [maxX, maxX]];
    chart.setOption({
      tooltip: makeTooltip(),
      grid: { left: 48, right: 12, top: 12, bottom: 24 },
      xAxis: { type: "value", name: "理论分位数", ...commonAxis() },
      yAxis: { type: "value", name: "实际分位数", ...commonAxis() },
      series: [
        { type: "line", data: refLine, smooth: false, lineStyle: { color: "rgba(210,153,34,0.5)", type: "dashed", width: 2 }, symbol: "none", z: 0 },
        { type: "scatter", data: theoreticalScaled.map((v, i) => [v, rets[i]]), symbolSize: 3, itemStyle: { color: "rgba(88,166,255,0.6)" }, z: 1 },
      ],
    });
  }

  function buildContributionRows(data) {
    if (Array.isArray(data.stock_contributions) && data.stock_contributions.length) {
      return data.stock_contributions.map((row) => ({
        symbol: row.symbol,
        pnl: sn(row.pnl) || 0,
        ratio: sn(row.contribution_ratio) || 0,
      })).sort((a, b) => Math.abs(b.pnl) - Math.abs(a.pnl)).slice(0, 20);
    }
    const trades = Array.isArray(data.trades) ? data.trades : [];
    const buckets = {};
    trades.forEach((trade) => {
      const symbol = trade.symbol;
      if (!symbol) return;
      if (!buckets[symbol]) buckets[symbol] = { symbol, buy: 0, sell: 0, cost: 0 };
      const value = Math.abs(sn(trade.trade_value ?? trade.tradeValue) || 0);
      const cost = Math.abs(sn(trade.trade_cost ?? trade.tradeCost) || 0);
      const dir = String(trade.trade_dir ?? trade.tradeDir ?? "").toLowerCase();
      if (dir === "buy") buckets[symbol].buy += value;
      else if (dir === "sell") buckets[symbol].sell += value;
      buckets[symbol].cost += cost;
    });
    const holdings = Array.isArray(data.daily_holdings) ? data.daily_holdings : [];
    const finalDate = holdings.reduce((latest, row) => {
      const date = normalizeDate(row.date);
      return date > latest ? date : latest;
    }, "");
    holdings.forEach((row) => {
      if (normalizeDate(row.date) !== finalDate || !row.symbol) return;
      if (!buckets[row.symbol]) buckets[row.symbol] = { symbol: row.symbol, buy: 0, sell: 0, cost: 0 };
      buckets[row.symbol].finalValue = sn(row.market_value ?? row.marketValue) || 0;
    });
    const rows = Object.values(buckets).map((row) => ({
      symbol: row.symbol,
      pnl: row.sell + (row.finalValue || 0) - row.buy - row.cost,
      ratio: 0,
    }));
    const totalAbs = rows.reduce((sum, row) => sum + Math.abs(row.pnl), 0) || 1;
    rows.forEach((row) => { row.ratio = row.pnl / totalAbs; });
    return rows.sort((a, b) => Math.abs(b.pnl) - Math.abs(a.pnl)).slice(0, 20);
  }

  function renderContributionChart(data) {
    const chart = initChart("contributionChart");
    if (!chart) return;
    const rows = buildContributionRows(data || {});
    if (!rows.length) {
      chart.setOption({
        title: { text: "暂无成交明细，无法计算贡献", textStyle: { color: "#6e7681", fontSize: 13 }, left: "center", top: "center" },
        xAxis: { show: false }, yAxis: { show: false },
      }, true);
      return;
    }
    const ordered = [...rows].reverse();
    chart.setOption({
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: "rgba(22,27,34,0.92)",
        borderColor: "rgba(139,148,158,0.2)",
        textStyle: { color: "#e6edf3", fontSize: 12 },
        formatter: (params) => {
          const item = ordered[params[0].dataIndex];
          return item.symbol + "<br>贡献占比: " + pctSigned(item.ratio, 2) + "<br>近似PNL: " + num(item.pnl, 2);
        },
      },
      grid: { left: 92, right: 28, top: 20, bottom: 36, containLabel: true },
      xAxis: { type: "value", name: "贡献占比", ...commonAxis(), axisLabel: { ...commonAxis().axisLabel, formatter: (v) => v.toFixed(1) + "%" } },
      yAxis: { type: "category", data: ordered.map((row) => row.symbol), ...commonAxis(), axisLabel: { ...commonAxis().axisLabel, fontFamily: "monospace" } },
      series: [{
        name: "贡献占比", type: "bar", data: ordered.map((row) => row.ratio * 100), barWidth: "62%",
        itemStyle: { color: (params) => params.value >= 0 ? "rgba(63,185,80,0.72)" : "rgba(248,81,73,0.72)" },
        label: { show: true, position: "right", color: "#8b949e", formatter: (p) => p.value.toFixed(2) + "%" },
      }],
    }, true);
  }

  function jStatNormalInv(p) {
    if (p <= 0) return -Infinity;
    if (p >= 1) return Infinity;
    const a = [-3.969683028665376e1, 2.209460984245205e2, -2.759285104469687e2, 1.38357751867269e2, -3.066479806614716e1, 2.506628277459239];
    const b = [-5.447609879822406e1, 1.615858368580409e2, -1.556989798598866e2, 6.680131188771973e1, -1.328068155288572e1];
    const c = [-7.784894002430293e-3, -3.223964580411365e-1, -2.400758277161838e0, -2.549732539343734e0, 4.374664141464968e0, 2.938163982698783e0];
    const d = [7.784695709041462e-3, 3.224671290700398e-1, 2.445134137142996e0, 3.754408661907416e0];
    let q = p - 0.5;
    let r, v;
    if (Math.abs(q) <= 0.425) {
      r = 0.180625 - q * q;
      v = q * (((((a[5] * r + a[4]) * r + a[3]) * r + a[2]) * r + a[1]) * r + a[0]);
      v /= (((((b[4] * r + b[3]) * r + b[2]) * r + b[1]) * r + b[0]) * r + 1);
    } else {
      r = Math.sqrt(-Math.log(Math.min(p, 1 - p)));
      if (r > 5) r = 5;
      v = (((((c[5] * r + c[4]) * r + c[3]) * r + c[2]) * r + c[1]) * r + c[0]);
      v /= ((((d[3] * r + d[2]) * r + d[1]) * r + d[0]) * r + 1);
      if (q < 0) v = -v;
    }
    return v;
  }

  /* ––––––– CONFIG & NOTES ––––––– */
  function renderConfig(data) {
    const config = data.config || {};
    el.configPanel.innerHTML = "";
    if (data.generated_at) {
      const row = document.createElement("div");
      row.innerHTML = "<dt>生成时间</dt><dd>" + fmtDate(data.generated_at) + "</dd>";
      el.configPanel.appendChild(row);
    }
    Object.entries(config).forEach(([k, v]) => {
      const row = document.createElement("div");
      const val = typeof v === "object" ? JSON.stringify(v) : String(v ?? "--");
      row.innerHTML = "<dt>" + humanKey(k) + "</dt><dd>" + escapeHtml(val) + "</dd>";
      el.configPanel.appendChild(row);
    });
  }

  function renderNotes(data) {
    const notes = Array.isArray(data.notes) ? data.notes : [];
    el.notesPanel.innerHTML = notes.length ? "<ul>" + notes.map((n) => "<li>" + escapeHtml(n) + "</li>").join("") + "</ul>" : "<p style='color:var(--text-subtle);font-size:0.82rem;padding:0.5rem 0.75rem;margin:0;'>无研究备注</p>";
  }

  /* ––––––– RENDER ALL ––––––– */
  function renderAllCharts() {
    if (!filteredDaily.length) {
      Object.values(charts).forEach((chart) => {
        try {
          chart.clear();
          chart.setOption({
            title: { text: "当前日期范围无数据", textStyle: { color: "#6e7681", fontSize: 13 }, left: "center", top: "center" },
            xAxis: { show: false },
            yAxis: { show: false },
          });
        } catch (e) { /* */ }
      });
      return;
    }
    renderKPI(filteredDaily);
    renderEquityChart(filteredDaily);
    renderExcessChart(filteredDaily);
    renderDailyReturnChart(filteredDaily);
    renderContributionChart(rawData);
    renderMonthlyHeatmap(rawData);
    renderRollingSharpe(filteredDaily);
    renderRollingDrawdown(filteredDaily);
    renderHistogram(filteredDaily);
    renderQQ(filteredDaily);
    renderConfig(rawData);
    renderNotes(rawData);
  }

  /* ––––––– EXPORTS ––––––– */
  function exportCSV() {
    if (!filteredDaily.length) return setStatus("没有数据可以导出", "error");
    const headers = ["日期", "净收益", "毛收益", "净值", "回撤", "换手", "持仓数", "持仓代码"];
    const rows = filteredDaily.map((r) => [r.date, r.netReturn, r.grossReturn, r.equity, r.drawdown, r.turnover, r.holdings, '"' + (r.holdingsSymbols || "") + '"']);
    const csv = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    downloadFile(csv, "qlib_backtest_detail.csv", "text/csv");
    setStatus("CSV 已导出", "success");
  }

  function exportConfigJSON() {
    if (!rawData) return setStatus("没有配置数据", "error");
    const out = { generated_at: rawData.generated_at, config: rawData.config, notes: rawData.notes, metrics: rawData.metrics };
    downloadFile(JSON.stringify(out, null, 2), "qlib_config.json", "application/json");
    setStatus("配置 JSON 已导出", "success");
  }

  function exportSnapshot() {
    const links = [];
    Object.entries(charts).forEach(([id, c]) => {
      if (c && !c.isDisposed()) {
        try {
          const url = c.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: currentTheme === "dark" ? "#0d1117" : "#f6f8fa" });
          links.push({ id, url });
        } catch (e) { /* skip */ }
      }
    });
    if (links.length === 0) return setStatus("没有可导出的图表", "error");
    links.forEach((l, i) => {
      const a = document.createElement("a");
      a.href = l.url;
      a.download = "chart_" + l.id + "_" + Date.now() + ".png";
      setTimeout(() => a.click(), i * 100);
    });
    setStatus("已导出 " + links.length + " 张图表快照", "success");
  }

  function downloadFile(content, filename, mimeType) {
    const blob = new Blob([content], { type: mimeType + ";charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = filename; a.click();
    URL.revokeObjectURL(url);
  }

  /* ––––––– UI HELPERS ––––––– */
  function setStatus(msg, tone) {
    if (!el.loadStatus) return;
    el.loadStatus.textContent = msg;
    el.loadStatus.className = "status-text";
    if (tone === "success") el.loadStatus.classList.add("is-success");
    else if (tone === "error") el.loadStatus.classList.add("is-error");
  }

  /* ––––––– INIT ––––––– */
  function init() {
    cacheDom();
    bindEvents();
    const today = new Date().toISOString().slice(0, 10);
    el.startDate.max = today;
    el.endDate.max = today;
    el.queryDate.value = today;
    el.queryDate.max = today;
    loadDemoData();
    loadBenchmarkData();
  }

  // Resize handler — throttled, only resizes existing charts
  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      Object.values(charts).forEach((c) => { try { c.resize(); } catch (e) { /* */ } });
    }, 300);
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
