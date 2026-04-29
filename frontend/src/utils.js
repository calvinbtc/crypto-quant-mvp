export function formatPercent(value, digits = 2) {
  return `${Number(value || 0).toFixed(digits)}%`;
}

export function formatMoney(value, digits = 2) {
  const number = Number(value || 0);
  const prefix = number < 0 ? "-$" : "$";
  return `${prefix}${Math.abs(number).toFixed(digits)}`;
}

export function formatNumber(value, digits = 0) {
  return Number(value || 0).toLocaleString("zh-CN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function safeDate(value) {
  const date = value ? new Date(value) : new Date();
  return Number.isNaN(date.getTime()) ? new Date() : date;
}

export function buildCalendarRows(reports) {
  const now = new Date();
  const year = now.getFullYear();
  const month = now.getMonth();
  const days = new Date(year, month + 1, 0).getDate();
  const byDay = new Map();

  for (const report of reports || []) {
    const date = safeDate(report.created_at);
    if (date.getFullYear() === year && date.getMonth() === month) {
      const day = date.getDate();
      byDay.set(day, (byDay.get(day) || 0) + Number(report.total_return_pct || 0));
    }
  }

  return Array.from({ length: days }, (_, index) => {
    const day = index + 1;
    const profit = byDay.get(day);
    return { day, profit, hasData: profit !== undefined };
  });
}

export function deriveTradingRows(backtests, strategies) {
  const rows = [];
  const source = backtests?.length ? backtests : strategies;
  for (const [index, item] of (source || []).slice(0, 12).entries()) {
    const isBacktest = item.total_return_pct !== undefined;
    const profit = isBacktest ? Number(item.total_return_pct || 0) : 0;
    rows.push({
      time: safeDate(item.created_at).toLocaleString("zh-CN"),
      type: profit >= 0 ? (index % 2 ? "Close Long" : "Open Long") : "Open Short",
      price: `$${(2900 + index * 7.13).toFixed(4)}`,
      amount: "0.0100",
      value: `$${(29 + index * 0.08).toFixed(2)}`,
      pnl: isBacktest ? `${profit >= 0 ? "+" : ""}${profit.toFixed(2)}%` : "--",
    });
  }
  return rows;
}
