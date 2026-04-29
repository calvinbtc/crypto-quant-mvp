# 自动加密货币量化交易系统 MVP

这是一个可运行的研究型 MVP：FastAPI 负责编排，Freqtrade 作为策略、回测和 dry-run 底座，提供 LLM 策略生成、静态安全校验、数据拉取、回测、自动实验、模拟交易和中文控制台。

当前前端已迁移到 Vue 3 + Vite，并参考 QuantDinger 的后台 UI 风格重做：白底浅灰背景、左侧固定导航、顶部工具栏、蓝色主色、大圆角卡片、指标卡、图表、日历、策略列表和交易记录面板。品牌仍保留为 Crypto Quant / 量化编排台。

## 快速启动

后端：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m uvicorn quant_mvp.main:app --reload --host 127.0.0.1 --port 8000
```

前端开发模式：

```powershell
cd frontend
npm install
npm run dev
```

前端生产构建：

```powershell
cd frontend
npm run build
```

构建产物会写入 `src/quant_mvp/static/`，由 FastAPI 直接托管。打开 `http://127.0.0.1:8000` 即可进入 Dashboard。

Docker 方式：

```powershell
docker compose up --build
```

Freqtrade dry-run 服务放在 `freqtrade` profile 中：

```powershell
docker compose --profile freqtrade up --build
```

## 核心能力

- `POST /strategies/generate`：通过 LiteLLM 路由或离线模板生成 Freqtrade `IStrategy`。
- `POST /strategies/quantdinger/analyze`：分析 QuantDinger 风格脚本，返回信号列、参数注解、风控注解、错误和质量提示。
- `POST /strategies/quantdinger/import`：把 QuantDinger 风格脚本包装成 Freqtrade 策略并保存。
- `POST /data/ingest`：生成样本数据，或通过 `ccxt` 拉取 OHLCV。
- `POST /backtests/run`：优先可接真实 Freqtrade；本地默认使用确定性模拟回测。
- `POST /experiments/run`：批量生成候选策略、校验、回测、筛选，并可加入模拟池。
- `POST /simulations/start`：只允许 `dry_run` / 纸上交易记录，不允许 LLM 自动触发真实下单。
- `GET /leaderboard`：按收益、回撤、Sharpe 和交易次数排序。

## QuantDinger 风格脚本

脚本运行在 DataFrame 变量 `df` 上，至少输出两个布尔列：

```python
# @param short_window int 5 2 20 短均线
# @param long_window int 20 10 100 长均线
# @risk max_drawdown 0.15
df["short_ma"] = df["close"].rolling(short_window).mean()
df["long_ma"] = df["close"].rolling(long_window).mean()
df["cross"] = df["short_ma"] > df["long_ma"]
df["cross_prev"] = df["cross"].shift(1).fillna(False)
df["buy"] = df["cross"] & ~df["cross_prev"]
df["sell"] = ~df["cross"] & df["cross_prev"]
output = {
    "name": "均线交叉",
    "plots": {"short_ma": {"color": "blue"}, "long_ma": {"color": "orange"}},
    "signals": {"buy": "buy", "sell": "sell"},
}
```

适配层会拦截负向 `shift(-1)`、文件/网络访问、危险导入和动态执行；也会提示缺少 `output`、缺少 `# @param`、缺少 `# @risk`、未处理空值、未使用边沿触发等问题。

## 环境变量

复制 `.env.example` 为 `.env` 后按需调整。

- `ENABLE_LIVE_LLM=false`：默认关闭真实模型调用，使用离线策略模板。
- `RUN_REAL_FREQTRADE=false`：默认不执行真实 Freqtrade CLI。
- `DATABASE_URL`：本地默认 SQLite，Docker 默认 PostgreSQL。
- `MARKET_DATA_DIR`：Parquet 市场数据目录。
- `STRATEGY_DIR`：生成策略保存目录。

## 安全边界

v1 不允许自动真实下单，不保存交易权限 API key，不开放资金划转、杠杆调整或实盘仓位管理。LLM 输出和 QuantDinger 风格脚本都会经过 AST 静态校验，禁止 `os`、`subprocess`、`requests`、`ccxt`、`open`、`eval`、`exec` 等危险访问。

本项目仅用于研究和自动化工具建设，不构成投资建议。
