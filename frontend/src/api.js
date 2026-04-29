export async function apiGet(path) {
  const response = await fetch(path);
  return parseResponse(response);
}

export async function apiPost(path, body) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return parseResponse(response);
}

async function parseResponse(response) {
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `请求失败：${response.status}`);
  }
  return payload;
}

export async function loadWorkspaceData() {
  const [leaderboard, strategies, backtests, simulations, datasets] = await Promise.all([
    apiGet("/leaderboard"),
    apiGet("/strategies"),
    apiGet("/backtests"),
    apiGet("/simulations"),
    apiGet("/data/datasets"),
  ]);
  return { leaderboard, strategies, backtests, simulations, datasets };
}

export function baseSpec(data = {}) {
  return {
    name: data.name || "Trend Guard",
    exchange: data.exchange || "binance",
    market_type: data.market_type || "futures",
    symbol: data.symbol || "BTC/USDT:USDT",
    timeframe: data.timeframe || "5m",
    objective: data.objective || "趋势跟随，控制回撤，避免过度交易",
    indicators: data.indicators || ["EMA", "RSI", "ATR", "volume"],
    risk_policy: {
      max_drawdown_pct: Number(data.max_drawdown_pct || 20),
      max_position_pct: Number(data.max_position_pct || 20),
      max_leverage: Number(data.max_leverage || 1),
      daily_loss_limit_pct: Number(data.daily_loss_limit_pct || 5),
      min_trades: Number(data.min_trades || 10),
      min_sharpe: Number(data.min_sharpe || 0),
    },
    parameter_space: {},
    prompt_context: data.prompt_context || "",
  };
}
