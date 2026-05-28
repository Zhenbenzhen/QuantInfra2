(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const cache = new Map();
  const state = {
    summary: null,
    holdings: [],
    trades: [],
    daily: [],
    dates: [],
    selectedDate: "",
    selectedSymbol: "",
    chart: null,
  };

  const mockData = {
    daily_returns: [
      { date: "2025-01-02", net_return: 0, equity: 1 },
      { date: "2025-01-03", net_return: 0.012, equity: 1.012 },
      { date: "2025-01-06", net_return: -0.006, equity: 1.006 },
      { date: "2025-01-07", net_return: 0.018, equity: 1.024 },
    ],
    daily_holdings: [
      { date: "2025-01-03", symbol: "SH600000", amount: 1000, price: 10, market_value: 10000, weight: 0.5 },
      { date: "2025-01-03", symbol: "SZ000001", amount: 1200, price: 8, market_value: 9600, weight: 0.48 },
      { date: "2025-01-06", symbol: "SH600000", amount: 1000, price: 10.3, market_value: 10300, weight: 0.5 },
      { date: "2025-01-07", symbol: "SH600000", amount: 1000, price: 10.8, market_value: 10800, weight: 0.5 },
    ],
    trades: [
      { date: "2025-01-03", symbol: "SH600000", amount: 1000, deal_amount: 1000, trade_price: 10, trade_value: 10000, trade_cost: 5, trade_dir: "buy" },
      { date: "2025-01-07", symbol: "SH600000", amount: -500, deal_amount: 500, trade_price: 10.8, trade_value: 5400, trade_cost: 5, trade_dir: "sell" },
    ],
  };

  function sn(value) { const number = Number(value); return Number.isFinite(number) ? number : null; }
  function dateOnly(value) { return String(value || "").slice(0, 10); }
  function num(value, digits) { const number = sn(value); return number == null ? "--" : number.toLocaleString("zh-CN", { maximumFractionDigits: digits ?? 2, minimumFractionDigits: digits ?? 0 }); }
  function pct(value, digits) { const number = sn(value); return number == null ? "--" : (number * 100).toFixed(digits ?? 2) + "%"; }
  function escapeHtml(value) { return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/\"/g, "&quot;").replace(/'/g, "&#039;"); }
  function toneClass(value) { const number = sn(value) || 0; return number > 0 ? "positive" : number < 0 ? "negative" : ""; }

  async function cachedText(url) {
    if (cache.has(url)) return cache.get(url);
    const promise = fetch(url).then((response) => {
      if (!response.ok) throw new Error(url + " " + response.status);
      return response.text();
    });
    cache.set(url, promise);
    return promise;
  }

  async function cachedJson(url) {
    const text = await cachedText(url);
    return JSON.parse(text);
  }

  async function cachedTextAny(urls) {
    const errors = [];
    for (const url of urls) {
      try {
        return { url, text: await cachedText(url) };
      } catch (error) {
        errors.push(error.message || String(error));
      }
    }
    throw new Error(errors.join("; "));
  }

  async function cachedJsonAny(urls) {
    const result = await cachedTextAny(urls);
    return { url: result.url, data: JSON.parse(result.text) };
  }

  function readFileText(input) {
    const file = input.files && input.files[0];
    if (!file) return Promise.resolve(null);
    return file.text();
  }

  function parseCsv(text) {
    const lines = String(text || "").trim().split(/\r?\n/).filter(Boolean);
    if (!lines.length) return [];
    const headers = splitCsvLine(lines[0]).map((header) => header.trim());
    return lines.slice(1).map((line) => {
      const values = splitCsvLine(line);
      const row = {};
      headers.forEach((header, index) => { row[header] = coerce(values[index]); });
      return row;
    });
  }

  function splitCsvLine(line) {
    const out = [];
    let current = "";
    let quoted = false;
    for (let index = 0; index < line.length; index += 1) {
      const char = line[index];
      if (char === '"') { quoted = !quoted; continue; }
      if (char === "," && !quoted) { out.push(current); current = ""; continue; }
      current += char;
    }
    out.push(current);
    return out;
  }

  function coerce(value) {
    const trimmed = String(value ?? "").trim();
    if (trimmed === "") return "";
    const number = Number(trimmed);
    return Number.isFinite(number) ? number : trimmed;
  }

  async function loadData() {
    setStatus("正在加载数据...", "");
    let data = null;
    const loaded = [];
    try {
      const summary = await cachedJsonAny([
        "../artifacts/lgbm_backtest_summary.json",
        "/artifacts/lgbm_backtest_summary.json",
        "../reports/artifacts/lgbm_backtest_summary.json",
        "data/lgbm_backtest_summary.json",
      ]);
      data = summary.data;
      loaded.push(summary.url);
    } catch (error) {
      data = mockData;
      setStatus("未找到回测 JSON，已使用 mock 数据。", "error");
    }

    state.summary = data;
    state.daily = normalizeDaily(data.daily_returns || mockData.daily_returns);
    state.holdings = normalizeHoldings(data.daily_holdings || []);
    state.trades = normalizeTrades(data.trades || []);

    try {
      const result = await cachedTextAny([
        "../backtest_results/daily_holdings.csv",
        "/backtest_results/daily_holdings.csv",
        "../reports/backtest_results/daily_holdings.csv",
        "data/daily_holdings.csv",
      ]);
      const csvHoldings = parseCsv(result.text);
      if (csvHoldings.length) state.holdings = normalizeHoldings(csvHoldings);
      if (csvHoldings.length) loaded.push(result.url);
    } catch (error) { /* JSON holdings or mock data are enough for offline demo. */ }

    try {
      const result = await cachedTextAny([
        "../backtest_results/turnover_details.csv",
        "/backtest_results/turnover_details.csv",
        "../reports/backtest_results/turnover_details.csv",
        "data/turnover_details.csv",
      ]);
      const csvTrades = parseCsv(result.text);
      if (csvTrades.length) state.trades = normalizeTrades(csvTrades);
      if (csvTrades.length) loaded.push(result.url);
    } catch (error) { /* JSON trades or mock data are enough for offline demo. */ }

    if (loaded.length) setStatus("已加载真实数据：" + loaded.join("，"), "success");

    if (!state.holdings.length) state.holdings = normalizeHoldings(mockData.daily_holdings);
    if (!state.trades.length) state.trades = normalizeTrades(mockData.trades);
    state.dates = Array.from(new Set([...state.daily.map((row) => row.date), ...state.holdings.map((row) => row.date), ...state.trades.map((row) => row.date)])).sort();
    initControls();
    renderDate(state.dates[state.dates.length - 1]);
  }

  function normalizeDaily(rows) {
    return rows.map((row) => ({ date: dateOnly(row.date), netReturn: sn(row.net_return ?? row.netReturn) || 0, equity: sn(row.equity) ?? 1 })).filter((row) => row.date).sort((a, b) => a.date.localeCompare(b.date));
  }

  function normalizeHoldings(rows) {
    return rows.map((row) => ({
      date: dateOnly(row.date),
      symbol: String(row.symbol || ""),
      amount: sn(row.amount) || 0,
      price: sn(row.price) || 0,
      marketValue: sn(row.market_value ?? row.marketValue) || 0,
      weight: sn(row.weight) || 0,
    })).filter((row) => row.date && row.symbol).sort((a, b) => a.date.localeCompare(b.date) || a.symbol.localeCompare(b.symbol));
  }

  function normalizeTrades(rows) {
    return rows.map((row) => ({
      date: dateOnly(row.date),
      symbol: String(row.symbol || ""),
      amount: sn(row.amount) || 0,
      dealAmount: Math.abs(sn(row.deal_amount ?? row.dealAmount ?? row.amount) || 0),
      tradePrice: sn(row.trade_price ?? row.tradePrice) || 0,
      tradeValue: Math.abs(sn(row.trade_value ?? row.tradeValue) || 0),
      tradeCost: sn(row.trade_cost ?? row.tradeCost) || 0,
      tradeDir: String(row.trade_dir ?? row.tradeDir ?? "").toLowerCase(),
    })).filter((row) => row.date && row.symbol).sort((a, b) => a.date.localeCompare(b.date));
  }

  function initControls() {
    const input = $("queryDate");
    if (state.dates.length) {
      input.min = state.dates[0];
      input.max = state.dates[state.dates.length - 1];
      input.value = input.max;
    }
    $("dataSummary").textContent = state.dates.length + " 个交易日 / " + state.holdings.length + " 条持仓 / " + state.trades.length + " 条成交";
    $("queryBtn").addEventListener("click", () => renderDate(input.value));
    $("prevDate").addEventListener("click", () => moveDate(-1));
    $("nextDate").addEventListener("click", () => moveDate(1));
    $("importBtn").addEventListener("click", importLocalFiles);
    input.addEventListener("keydown", (event) => { if (event.key === "Enter") renderDate(input.value); });
    window.addEventListener("resize", () => { if (state.chart) state.chart.resize(); });
  }

  async function importLocalFiles() {
    const loaded = [];
    const jsonText = await readFileText($("jsonFile"));
    if (jsonText) {
      const data = JSON.parse(jsonText);
      state.summary = data;
      state.daily = normalizeDaily(data.daily_returns || mockData.daily_returns);
      state.holdings = normalizeHoldings(data.daily_holdings || []);
      state.trades = normalizeTrades(data.trades || []);
      loaded.push("JSON");
    }

    const holdingsText = await readFileText($("holdingsFile"));
    if (holdingsText) {
      const rows = parseCsv(holdingsText);
      if (rows.length) state.holdings = normalizeHoldings(rows);
      loaded.push("持仓 CSV");
    }

    const tradesText = await readFileText($("tradesFile"));
    if (tradesText) {
      const rows = parseCsv(tradesText);
      if (rows.length) state.trades = normalizeTrades(rows);
      loaded.push("成交 CSV");
    }

    if (!loaded.length) {
      setStatus("请选择要导入的 JSON 或 CSV 文件。", "error");
      return;
    }

    refreshAfterDataChange("已导入本地文件：" + loaded.join("，"));
  }

  function refreshAfterDataChange(message) {
    state.dates = Array.from(new Set([...state.daily.map((row) => row.date), ...state.holdings.map((row) => row.date), ...state.trades.map((row) => row.date)])).sort();
    $("dataSummary").textContent = state.dates.length + " 个交易日 / " + state.holdings.length + " 条持仓 / " + state.trades.length + " 条成交";
    if (state.dates.length) {
      $("queryDate").min = state.dates[0];
      $("queryDate").max = state.dates[state.dates.length - 1];
      renderDate(state.dates[state.dates.length - 1]);
    }
    setStatus(message, "success");
  }

  function nearestDate(date) {
    if (!date || !state.dates.length) return { date: "", exact: false };
    if (state.dates.includes(date)) return { date, exact: true };
    const target = new Date(date + "T00:00:00").getTime();
    let best = state.dates[0];
    let bestDiff = Infinity;
    state.dates.forEach((item) => {
      const diff = Math.abs(new Date(item + "T00:00:00").getTime() - target);
      if (diff < bestDiff) { best = item; bestDiff = diff; }
    });
    return { date: best, exact: false };
  }

  function moveDate(step) {
    const current = nearestDate($("queryDate").value || state.selectedDate).date;
    const index = state.dates.indexOf(current);
    const next = state.dates[Math.max(0, Math.min(state.dates.length - 1, index + step))];
    renderDate(next);
  }

  function renderDate(rawDate) {
    const nearest = nearestDate(rawDate);
    if (!nearest.date) return;
    state.selectedDate = nearest.date;
    $("queryDate").value = nearest.date;
    $("nearestNotice").textContent = nearest.exact ? "" : "已定位到最近交易日 " + nearest.date;
    const rows = state.holdings.filter((row) => row.date === nearest.date);
    renderHoldings(rows);
    const firstSymbol = rows[0]?.symbol || state.trades.find((trade) => trade.date === nearest.date)?.symbol || state.trades[0]?.symbol || "SH600000";
    renderStock(firstSymbol);
  }

  function renderHoldings(rows) {
    $("holdingsCount").textContent = rows.length + " 条";
    if (!rows.length) {
      $("holdingsBody").innerHTML = '<tr><td class="empty-row" colspan="6">当日无持仓记录</td></tr>';
      return;
    }
    $("holdingsBody").innerHTML = rows.map((row) => {
      const dayReturn = computeDayReturn(row);
      const cumulativePnl = computeCumulativePnl(row.symbol, row.date, row.price, row.amount);
      return '<tr>' +
        '<td><button class="symbol-btn" type="button" data-symbol="' + escapeHtml(row.symbol) + '">' + escapeHtml(row.symbol) + '</button></td>' +
        '<td>' + num(row.amount, 2) + '</td>' +
        '<td>' + num(row.marketValue, 2) + '</td>' +
        '<td>' + pct(row.weight, 2) + '</td>' +
        '<td class="' + toneClass(dayReturn) + '">' + pct(dayReturn, 2) + '</td>' +
        '<td class="' + toneClass(cumulativePnl) + '">' + num(cumulativePnl, 2) + '</td>' +
      '</tr>';
    }).join("");
    document.querySelectorAll(".symbol-btn").forEach((button) => button.addEventListener("click", () => renderStock(button.dataset.symbol)));
  }

  function computeDayReturn(row) {
    const history = state.holdings.filter((item) => item.symbol === row.symbol && item.date < row.date && item.price > 0).sort((a, b) => b.date.localeCompare(a.date));
    const previous = history[0];
    if (!previous || !previous.price || !row.price) return null;
    return row.price / previous.price - 1;
  }

  function computeCumulativePnl(symbol, date, currentPrice, currentAmount) {
    const trades = state.trades.filter((trade) => trade.symbol === symbol && trade.date <= date).sort((a, b) => a.date.localeCompare(b.date));
    let quantity = 0;
    let costBasis = 0;
    let realized = 0;
    trades.forEach((trade) => {
      const amount = trade.dealAmount || Math.abs(trade.amount);
      if (!amount || !trade.tradePrice) return;
      if (trade.tradeDir === "buy") {
        quantity += amount;
        costBasis += amount * trade.tradePrice + trade.tradeCost;
      } else if (trade.tradeDir === "sell" && quantity > 0) {
        const closed = Math.min(amount, quantity);
        const averageCost = costBasis / quantity;
        realized += closed * (trade.tradePrice - averageCost) - trade.tradeCost;
        quantity -= closed;
        costBasis -= averageCost * closed;
      }
    });
    if (!currentPrice || !currentAmount || quantity <= 0) return realized || null;
    const heldAmount = Math.min(Math.abs(currentAmount), quantity);
    const averageCost = costBasis / quantity;
    return realized + heldAmount * (currentPrice - averageCost);
  }

  async function getOhlc(symbol) {
    const key = "ohlc|" + symbol;
    if (cache.has(key)) return cache.get(key);
    const promise = Promise.resolve(buildMockOhlc(symbol));
    cache.set(key, promise);
    return promise;
  }

  function buildMockOhlc(symbol) {
    // Replace this mock with a real Tushare/yfinance call in a backend endpoint, then fetch that endpoint here.
    const dates = state.dates.length ? state.dates : mockData.daily_returns.map((row) => row.date);
    const priceByDate = new Map(state.holdings.filter((row) => row.symbol === symbol && row.price > 0).map((row) => [row.date, row.price]));
    state.trades.filter((trade) => trade.symbol === symbol && trade.tradePrice > 0).forEach((trade) => {
      if (!priceByDate.has(trade.date)) priceByDate.set(trade.date, trade.tradePrice);
    });
    const seed = symbol.split("").reduce((sum, char) => sum + char.charCodeAt(0), 0);
    let close = Array.from(priceByDate.values())[0] || 8 + (seed % 900) / 100;
    return dates.map((date, index) => {
      const anchored = priceByDate.get(date);
      const wave = Math.sin((index + seed) / 5) * 0.018 + Math.cos((index + seed) / 13) * 0.012;
      const nextClose = anchored || Math.max(0.5, close * (1 + wave));
      const open = close;
      const high = Math.max(open, nextClose) * (1 + 0.012 + ((seed + index) % 7) / 1000);
      const low = Math.min(open, nextClose) * (1 - 0.012 - ((seed + index) % 5) / 1000);
      const volume = 800000 + ((seed * 97 + index * 7919) % 600000);
      close = nextClose;
      return { date, open, close: nextClose, low, high, volume };
    });
  }

  async function renderStock(symbol) {
    state.selectedSymbol = symbol;
    $("chartTitle").textContent = symbol + " K 线";
    const allOhlc = await getOhlc(symbol);
    const selectedIndex = Math.max(0, allOhlc.findIndex((row) => row.date === state.selectedDate));
    const start = Math.max(0, selectedIndex - 60);
    const end = Math.min(allOhlc.length, selectedIndex + 61);
    const rows = allOhlc.slice(start, end);
    const dates = rows.map((row) => row.date);
    const candles = rows.map((row) => [row.open, row.close, row.low, row.high]);
    const macd = computeMacd(rows.map((row) => row.close));
    const rsi = computeRsi(rows.map((row) => row.close), 14);
    const marks = state.trades.filter((trade) => trade.symbol === symbol && dates.includes(trade.date)).map((trade) => ({
      name: trade.tradeDir === "sell" ? "卖" : "买",
      coord: [trade.date, trade.tradePrice],
      value: trade.tradeDir === "sell" ? "S" : "B",
      itemStyle: { color: trade.tradeDir === "sell" ? "#f85149" : "#3fb950" },
      label: { color: "#fff" },
    }));
    const chart = state.chart || echarts.init($("stockChart"), null, { renderer: "canvas" });
    state.chart = chart;
    chart.setOption({
      backgroundColor: "transparent",
      animation: false,
      tooltip: { trigger: "axis", axisPointer: { type: "cross" }, backgroundColor: "rgba(22,27,34,0.94)", borderColor: "rgba(139,148,158,0.25)", textStyle: { color: "#e6edf3" } },
      axisPointer: { link: [{ xAxisIndex: [0, 1, 2] }] },
      grid: [
        { left: 64, right: 28, top: 28, height: "48%" },
        { left: 64, right: 28, top: "61%", height: "15%" },
        { left: 64, right: 28, top: "80%", height: "12%" },
      ],
      xAxis: [dateAxis(dates, false), dateAxis(dates, false), dateAxis(dates, true)],
      yAxis: [valueAxis("价格"), valueAxis("MACD"), valueAxis("RSI")],
      dataZoom: [{ type: "inside", xAxisIndex: [0, 1, 2], start: 0, end: 100 }, { type: "slider", xAxisIndex: [0, 1, 2], bottom: 8, height: 18, textStyle: { color: "#8b949e" } }],
      series: [
        { name: symbol, type: "candlestick", data: candles, itemStyle: { color: "#3fb950", color0: "#f85149", borderColor: "#3fb950", borderColor0: "#f85149" }, markPoint: { data: marks, symbolSize: 32 } },
        { name: "DIF", type: "line", xAxisIndex: 1, yAxisIndex: 1, data: macd.dif, symbol: "none", lineStyle: { width: 1, color: "#58a6ff" } },
        { name: "DEA", type: "line", xAxisIndex: 1, yAxisIndex: 1, data: macd.dea, symbol: "none", lineStyle: { width: 1, color: "#d29922" } },
        { name: "MACD", type: "bar", xAxisIndex: 1, yAxisIndex: 1, data: macd.hist, itemStyle: { color: (params) => params.value >= 0 ? "rgba(63,185,80,0.65)" : "rgba(248,81,73,0.65)" } },
        { name: "RSI(14)", type: "line", xAxisIndex: 2, yAxisIndex: 2, data: rsi, symbol: "none", lineStyle: { width: 1.5, color: "#bc8cff" }, markLine: { symbol: "none", data: [{ yAxis: 70 }, { yAxis: 30 }], lineStyle: { color: "rgba(139,148,158,0.35)", type: "dashed" } } },
      ],
    }, true);
  }

  function dateAxis(dates, showLabel) {
    return { type: "category", data: dates, boundaryGap: false, axisLine: { lineStyle: { color: "rgba(139,148,158,0.25)" } }, axisLabel: { show: showLabel, color: "#8b949e", formatter: (value) => String(value).slice(5) }, axisPointer: { label: { show: true } } };
  }

  function valueAxis(name) {
    return { type: "value", scale: true, name, nameTextStyle: { color: "#8b949e" }, axisLabel: { color: "#8b949e" }, splitLine: { lineStyle: { color: "rgba(139,148,158,0.08)" } }, axisLine: { lineStyle: { color: "rgba(139,148,158,0.25)" } } };
  }

  function ema(values, span) {
    const k = 2 / (span + 1);
    const out = [];
    values.forEach((value, index) => { out[index] = index === 0 ? value : value * k + out[index - 1] * (1 - k); });
    return out;
  }

  function computeMacd(closes) {
    const ema12 = ema(closes, 12);
    const ema26 = ema(closes, 26);
    const dif = closes.map((_, index) => ema12[index] - ema26[index]);
    const dea = ema(dif, 9);
    const hist = dif.map((value, index) => (value - dea[index]) * 2);
    return { dif, dea, hist };
  }

  function computeRsi(closes, period) {
    const out = new Array(closes.length).fill(null);
    for (let index = period; index < closes.length; index += 1) {
      let gain = 0;
      let loss = 0;
      for (let cursor = index - period + 1; cursor <= index; cursor += 1) {
        const diff = closes[cursor] - closes[cursor - 1];
        if (diff >= 0) gain += diff;
        else loss -= diff;
      }
      out[index] = loss === 0 ? 100 : 100 - (100 / (1 + gain / loss));
    }
    return out;
  }

  function setStatus(message, tone) {
    const el = $("loadStatus");
    el.textContent = message;
    el.className = "status-text" + (tone ? " is-" + tone : "");
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", loadData);
  else loadData();
})();
