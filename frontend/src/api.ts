// Typed client for the Argus JSON API (backend/argus/api/server.py).

// Read-only combined view of every portfolio, served by the backend under this name.
export const ALL = "all";

export interface SearchHit { symbol: string; name: string | null; type: string | null }

export type Session = "pre" | "regular" | "post" | "closed";

export interface MarketStatus {
  session: Session;
  is_trading_day: boolean;
  is_half_day: boolean;
  now: string;
  next_open: string;
  next_close: string;
  last_close: string;
  last_session: string;
}

export interface Quote {
  symbol: string;
  price: number;
  prev_close: number | null;
  open: number | null;
  high: number | null;
  low: number | null;
  as_of: string;
  session_date: string; // YYYY-MM-DD trading day this price belongs to
  source: string;
  delayed: boolean;
  change: number | null;
  change_pct: number | null;
  // Pre-market / after-hours trading since the last regular close (`price` stays the regular one).
  ext_price: number | null;
  ext_as_of: string | null;
  ext_session: ExtSession | null;
  ext_change: number | null;
  ext_change_pct: number | null;
  // Cash per share that went ex this session: `change` is then the price move from the unadjusted close.
  ex_dividend?: number | null;
}

export type ExtSession = "pre" | "post";

export interface Lot {
  txn_id: number;
  kind: "OPENING" | "BUY";
  opened: string;
  qty: number;
  cost_per_share: number;
}

export interface Position {
  symbol: string;
  name: string | null;
  type: string | null;
  sector: string | null;
  qty: number;
  avg_cost: number | null;
  cost_basis: number;
  realized_pnl: number;
  first_opened: string;
  lot_count: number;
  price?: number;
  prev_close?: number | null;
  change_pct?: number | null;
  market_value?: number;
  unrealized_pnl?: number;
  unrealized_pct?: number | null;
  day_pnl?: number;
  // The position's own day return on Day P&L's base; differs from change_pct (the stock's move) only
  // when shares were bought or sold in the session (traded_in_session).
  position_day_pct?: number | null;
  traded_in_session?: boolean;
  ext_price?: number;
  ext_change_pct?: number | null;
  ext_session?: ExtSession;
  ext_as_of?: string;
  ext_pnl?: number;
  quote_as_of?: string;
  quote_source?: string;
  weight_pct: number | null;
  lots?: Lot[];
}

export interface Summary {
  portfolio: { id: number; name: string; benchmark: string };
  as_of: string;
  market: MarketStatus;
  totals: {
    market_value: number | null;
    cost_basis: number;
    day_pnl: number | null;
    day_pnl_pct: number | null;
    unrealized_pnl: number | null;
    unrealized_pct: number | null;
    realized_pnl: number;
    dividends: number;  // recorded DIVIDEND transactions + dividends_accrued
    dividends_accrued: number;  // estimated, from ex-dates held through that no DIVIDEND records yet
    position_count: number;
    fully_priced: boolean;
    // The benchmark's day change over day_pnl_pct's window: shares bought in the session count from
    // their fills, so the benchmark does too for that part (its fills, else its session mid).
    benchmark_day_pct?: number | null;
    bought_in_session?: boolean;
    ext_pnl: number | null;
    ext_pnl_pct: number | null;
    ext_session: ExtSession | null;
    ext_coverage_pct: number | null;
  };
  positions: Position[];
  // Positions fully closed in the last session: their Day P&L is in totals.day_pnl but in no row.
  closed_today?: ClosedPosition[];
  quote_errors?: Record<string, string>;
  split_warnings?: SplitWarning[];
}

/** A position fully closed in the last session; `price` is its exit (the fills, net of fees). */
export interface ClosedPosition {
  symbol: string; qty: number; price: number; prev_close: number | null; day_pnl: number;
}

/** A held symbol's split that no SPLIT transaction records (from Yahoo, or a quote's previous close). */
export interface SplitWarning {
  symbol: string; portfolio: string; date: string; ratio: number; label: string; source: "yahoo" | "quote";
  qty_before: number; qty_after: number; message: string; record: string; hint: string;
}

export interface PortfolioRef {
  id: number; name: string; benchmark: string;
  shared_with?: string[];  // your portfolio: the accounts it's shared with
  shared?: boolean; owner?: string;  // shared with you by `owner`, read-only
}

export interface HistoryResponse {
  symbol: string;
  interval: string;
  period: string;
  /** `provisional`: the last completed session built from the quote while Yahoo's bar is late (no volume). */
  bars: { ts: string; o: number; h: number; l: number; c: number; v: number | null; provisional?: boolean }[];
  indicators?: Record<string, (number | null)[] | Record<string, (number | null)[]>>;
}

/** Daily valuation ratios (by New York date) and quarterly revenue, for the price chart's panes. */
export interface FundamentalSeries {
  symbol: string; period: string;
  ratios: Record<string, [string, number | null][]>; medians: Record<string, number>; labels: Record<string, string>;
  revenue: { period_end: string; revenue: number; yoy_pct: number | null }[]; errors: Record<string, string>;
}

export interface Fundamentals {
  symbol: string;
  as_of: string;
  metrics: Record<string, number | null>;
  sources: Record<string, string>;
  /** Source and window of `metrics.beta`, e.g. "Finnhub, 5y monthly vs S&P 500"; null without a beta. */
  beta_basis?: string | null;
  /** Coverage of the SEC-based figures; null when SEC has nothing for the symbol. */
  sec?: SecCoverage | null;
  /** Parts that failed while the rest still loaded, e.g. price_history (returns, CAGR left null). */
  errors?: Record<string, string>;
}

/** How current SEC's XBRL data is: `stale` once its latest period is older than a newer report should be. */
export interface SecFreshness {
  latest_period: string | null;
  latest_period_age_days: number | null;
  stale: boolean;
}

export interface SecCoverage extends SecFreshness {
  fcf_ttm_quarters: string[] | null;  // newest first
  fcf_ttm_through: string | null;
  /** Quarters behind SEC's revenue_ttm, eps_ttm and revenue_growth_q_yoy_pct (newest first); null when the providers' were newer. */
  ttm_quarters?: string[] | null;
}

export interface FinancialPeriod {
  period_end: string;
  revenue?: number;
  gross_margin_pct?: number;
  operating_margin_pct?: number;
  net_margin_pct?: number;
  net_income?: number;
  eps_diluted?: number;
  /** Set when fiscal-Q4 EPS isn't filed for the quarter and was worked out from the full year. */
  eps_diluted_derived?: "net_income_per_share" | "annual_less_ytd" | "annual_less_quarters";
  /** Lines left empty because SEC's facts for the period contradict each other (a year smaller than a quarter). */
  withheld?: ("revenue" | "gross_profit" | "operating_income")[];
  free_cash_flow?: number;
}

export type EarningsResult = "beat" | "miss" | "in_line" | null;
export interface EarningsReport {
  period_end: string; report_date: string; timing: "bmo" | "amc" | "dmh" | null;
  eps_estimate: number | null; eps_actual: number | null; eps_basis: "adjusted" | "reported" | null;
  eps_replaced?: { source: "finnhub"; estimate: number | null; actual: number }; // GAAP actual, so Yahoo's pair is shown
  eps_surprise_pct: number | null; eps_result: EarningsResult;
  revenue_estimate: number | null; revenue_actual: number | null; revenue_surprise_pct: number | null;
  revenue_result: EarningsResult;
  reaction: {
    base_date: string; base_close: number; date: string | null; open_pct: number | null; close_pct: number;
    provisional: boolean; label: string | null;
  } | null;
}
export interface EarningsHistory {
  symbol: string; as_of: string; reports: EarningsReport[];
  next: { date: string; timing: "bmo" | "amc" | "dmh" | null; eps_estimate: number | null; revenue_estimate: number | null;
          status?: "awaiting"; note?: string } | null;  // awaiting: the date passed with no result yet (B-254)
}

/** The next 10-Q/10-K from EDGAR's filing index: its SEC deadline, an NT notice, overdue. */
export interface FilingStatus {
  last_form: "10-Q" | "10-K";
  last_period_end: string;
  last_filed: string;
  filer_category: string | null;
  next_form: "10-Q" | "10-K";
  next_period_end: string;
  next_due: string;
  nt_filed: string | null;
  extended_due: string | null;
  overdue: boolean;
  overdue_since: string | null;
}

/** A filing from EDGAR's index: 8-Ks carry their items in plain words. */
export interface SecFiling {
  form: string;
  description: string;
  filed: string;
  report_date: string | null;
  items: { item: string; label: string }[];
  url: string | null;
}

export interface RecentFilings {
  filings: SecFiling[];
  /** Insider trades (Form 4) are counted over the window, not listed. */
  form4_count: number;
  form4_window_days: number;
  last_form4: string | null;
}

export interface Financials extends SecFreshness {
  symbol: string;
  company: string | null;
  period: "quarterly" | "annual";
  units: Record<string, string>;
  periods: FinancialPeriod[];
  /** Null when EDGAR's filing index couldn't be read or the company files no 10-Q/10-K. */
  filing_status?: FilingStatus | null;
  /** Null when EDGAR's filing index couldn't be read. */
  recent_filings?: RecentFilings | null;
}

export interface Performance {
  portfolio: string;
  range: string;
  benchmark: string;
  provisional_today: boolean;
  summary: {
    start?: string; end?: string; sessions?: number; twr_pct?: number; benchmark_pct?: number | null;
    excess_pct?: number | null; max_drawdown_pct?: number; volatility_pct?: number | null; sharpe?: number | null;
    risk_sessions?: number; risk_note?: string | null;
    gain?: number; net_invested?: number; start_value?: number; end_value?: number;
    dividends_accrued?: number;  // estimated dividends from ex-dates held through, included in gain/TWR
  };
  dividends_accrued: { symbol: string; ex_date: string; per_share: number; shares: number; amount: number }[];
  series: { d: string; value: number; twr_pct: number; bench_pct: number | null }[];
}

export interface StreamUpdate {
  version: number;
  market: MarketStatus;
  stream: { state: "disabled" | "idle" | "connected" | "reconnecting"; symbols: number };
  quotes: Record<string, Quote>;
  alerts_fired?: FiredAlert[];
  portfolio?: Summary;
}

export class ApiError extends Error {
  constructor(public code: string, message: string, public hint?: string) {
    super(message);
  }
}

export type SignInMethod = "password" | "token";

export interface AuthStatus {
  required: boolean;
  authenticated: boolean;
  // How you can sign in: "password" once an account exists, "token" when ARGUS_TOKEN is set.
  methods: SignInMethod[];
  account: { id: number; username: string } | null;
  setup?: boolean;  // no account yet: the first one can be made from the UI (with the token, when one is set)
  signup?: boolean;  // the sign-in page offers Create account (every account is the same kind)
}

export interface AccountInfo { id: number; username: string; has_password: boolean; disabled: boolean; created_at: string; keys?: number }
export interface ApiKeyInfo {
  id: number; account_id: number; username?: string; name: string; prefix: string; created_at: string;
  expires_at: string | null; last_used_at: string | null; revoked_at: string | null; active: boolean;
}
/** A key just made: `key` is shown this once. */
export interface NewApiKey extends ApiKeyInfo { key: string }

/** Fired when the server wants a sign-in (an account exists or ARGUS_TOKEN is set, and the cookie is missing or stale). */
export const UNAUTHORIZED_EVENT = "argus:unauthorized";

async function get<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  const body = await r.json().catch(() => ({}));
  if (r.status === 401 && !path.startsWith("/api/auth/")) window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  if (!r.ok) {
    const e = body?.error ?? {};
    // A crash outside Argus's own errors has no JSON body: say so in words, not "Internal Server Error".
    throw new ApiError(e.code ?? `HTTP_${r.status}`, e.message ?? (r.status >= 500
      ? `Argus hit an unexpected error loading this (HTTP ${r.status}).` : `Request failed (HTTP ${r.status}).`),
      e.hint ?? (r.status >= 500 ? "Try again in a moment; details are in the server log." : undefined));
  }
  return body as T;
}

const enc = encodeURIComponent;
const send = <T>(method: string, path: string, body?: unknown) =>
  get<T>(path, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });

export type DcfMetricKey = "free_cash_flow" | "operating_cash_flow" | "net_income" | "revenue";
export interface DcfMetric {
  label: string; currency: string;
  base: number | null; base_end: string | null; base_basis: string | null;
  annual: { period_end: string; value: number }[];
  growth: { hist_3y: number | null; hist_5y: number | null; analyst: number | null; analyst_basis: string | null };
  multiple: { current: number | null; median_5y: number | null; p25_5y: number | null; p75_5y: number | null; points: number;
              history: { date: string; v: number }[] };
}
/** Saved calculator inputs; percentages are in percent (10 = 10%). */
export interface DcfInputs {
  metric: DcfMetricKey; base: number; years: number; growth: number; decay: number; multiple: number;
  target_return: number; dps: number; dividend_growth: number; share_change: number;
}
export interface DcfSaved { inputs: DcfInputs; updated_at: string }
export interface DcfData {
  symbol: string; company: string | null; price: number | null; market_cap: number | null; shares: number | null;
  dps: number; dividend_growth_5y: number | null; share_change: number | null; share_change_years: number | null;
  analyst_target: number | null; analyst_count: number | null;
  metrics: Record<DcfMetricKey, DcfMetric>; saved: DcfSaved | null;
}

export interface PortfolioDeletion {
  portfolio: PortfolioRef; dry_run: boolean; backup?: string;
  counts: { transactions: number; open_positions: number; targets: number; nav_days: number };
}

export interface Txn {
  id: number; type: string; symbol: string; qty: number; price: number; fee: number; amount: number;
  ts: string; note: string | null; source: string; external_id: string | null; deleted: boolean;
  portfolio?: string | null;
}

export interface ImportReport {
  portfolio: string | null; dry_run: boolean; lots: number; symbols: number;
  by_type: { OPENING: number; BUY: number }; opening_through: string | null;
  checks: { check: string; ok: boolean; detail: string }[];
  lot_preview: { symbol: string; type: string; date: string; qty: number; price: number }[];
  status: "ok" | "blocked"; creates_portfolio?: boolean; inserted?: number; skipped_existing?: number;
}

export interface RestoreReport {
  created_at: string | null; account?: string | null; dry_run: boolean; replace: boolean;
  will_remove: Record<string, number>; counts: Record<string, number>; backup?: string;
}

export interface TxnEdit { qty?: number; price?: number; fee?: number; date?: string; note?: string; dry_run: boolean }
export interface TxnEditResult {
  dry_run: boolean; before: Txn; after?: Txn; position: { before: PositionPreview; after: PositionPreview };
}

export interface TxnDraft {
  type: string; symbol: string; qty?: number; price?: number; fee?: number; amount?: number;
  date?: string; note?: string; idempotency_key?: string; dry_run?: boolean;
}

export interface PositionPreview { symbol: string; qty: number; avg_cost: number | null; cost_basis: number; realized_pnl: number }

export interface TxnResult {
  portfolio: string; dry_run: boolean; to_insert: number; skipped_existing: string[]; inserted_ids: number[];
  positions: { before: PositionPreview; after: PositionPreview }[];
  // A sell that closes a position held nowhere else switches off its price/cost alerts (B-191).
  closed_positions?: { symbol: string; still_held_elsewhere: boolean; alerts_deactivated: number[] }[];
}

export interface WatchlistSummary { name: string; count: number }

export interface WatchItem {
  symbol: string; note: string | null; added_at: string; quote: Quote | null; metrics: Record<string, number | null> | null;
}

export interface CalEvent {
  symbol: string; kind: "earnings" | "ex_dividend" | "dividend_pay"; date: string; hour: string | null; held: boolean;
  epsEstimate?: number; epsActual?: number; epsSurprisePct?: number; revenueEstimate?: number; revenueActual?: number;
  ex_date?: string;  // dividend_pay: the ex-date it belongs to
  entitled?: boolean | null;  // dividends: shares were held going into the ex-date (`held` = a position now); null: ex-date unknown
  estimated?: boolean;  // ex_dividend projected from the payment rhythm
  status?: "awaiting"; note?: string;  // earnings: the date passed with no result yet (late, or the date was wrong)
  confirmed?: boolean; provider_date?: string;  // earnings: dated by the release (an 8-K, or Yahoo's report), not the calendar's date
  per_share?: number; amount?: number;  // dividends: expected cash per share, and for the shares held into the ex-date
}

export interface AlertRule {
  id: number; symbol: string; kind: string; threshold: number; unit: string; label: string; note: string | null;
  active: boolean; created_by: string; last_fired?: { session_date: string; message: string };
  /** Where the last completed session's close stands against a price or moving-average alert's level (or why it
   * can't be judged); null for other kinds and inactive rules. On creating a moving-average alert it also has `text`
   * and `sma`. `distance_pct`: the close's signed distance from the level. */
  now?: {
    reason?: string; session?: string; close?: number; level?: number; distance_pct?: number | null;
    side?: "below" | "above" | "at"; period?: number; since?: string | null; sma?: number; text?: string;
  } | null;
  /** A price alert set before a stock split: judged on `level` ("adjusted"; `threshold` stays as set), or not
   * judged until the split is confirmed ("held"). */
  split?: { status: "adjusted" | "held"; threshold: number; level: number; factor: number; text: string;
    splits: { date: string; ratio: number; label: string; source: "yahoo" | "quote" }[] };
}

export type AlertKinds = Record<string, { label: string; unit: string; choices?: number[] }>;

export interface FiredAlert { alert_id: number; symbol: string; kind: string; message: string; note: string | null; session_date?: string; ts?: string }

export interface NoteItem {
  id: number; symbol: string; kind: "thesis" | "note"; text: string; review_on: string | null; archived: boolean;
  created_by: string; created_at: string; updated_at: string;
}

/** A note due for review (within a week, or overdue) on a held or watched symbol. */
/** The newest note with a review date on a symbol (older: its earlier open notes), due within a week or overdue. */
export interface DueNote extends NoteItem { held: boolean; lists: string[]; when: "overdue" | "today" | "this_week"; older: number;
  /** Sold all of it (held in none of your portfolios): the note is a re-entry plan or post-sale review. */
  closed_position: boolean }

export interface WeightRow { key: string; value: number; weight_pct: number }
export interface Concentration { top1_pct: number; top5_pct: number; top10_pct: number; hhi: number; effective_positions: number; positions: number }

export interface Exposure {
  portfolio: string; total_value: number; by_type: WeightRow[]; by_sector_direct: WeightRow[];
  by_sector_lookthrough: WeightRow[]; concentration: Concentration; funds_without_profile: string[];
  top_stock_exposure: { symbol: string; name?: string; direct: number; via_etfs: number; via: string[]; total: number; total_pct: number }[];
  /** Per fund, what its look-through holdings come from: every holding with a ticker in its latest SEC
   * filing ("sec"; unmatched_pct = stock weight with no ticker found), its published top 10, or nothing. */
  lookthrough?: { symbol: string; source: "sec" | "top_holdings" | null; as_of: string | null; holdings: number; unmatched_pct: number | null }[];
}

export interface DriftRow { key: string; value: number; weight_pct: number; target_pct: number | null; drift_pp?: number; trade_to_target?: number; outside_band?: boolean }
export interface Drift { portfolio: string; level: string; total_value: number; tolerance_pp: number; targets_sum_pct: number; untargeted_pct: number; rows: DriftRow[]; warnings: string[]; dry_run?: boolean }

export interface SimTrade { symbol: string; side: "BUY" | "SELL"; qty?: number; amount?: number; price?: number }
export interface SimResult {
  trades: { symbol: string; side: string; qty: number; price: number }[]; net_cash: number; realized_pnl_from_trades: number;
  value_before: number | null; value_after: number;
  positions_changed: { symbol: string; weight_before: number | null; weight_after: number; qty_after: number }[];
  concentration_before: Concentration; concentration_after: Concentration; sector_lookthrough_after: WeightRow[];
}

export interface CompareResult { fields: string[]; rows: Record<string, number | string | null>[]; errors: Record<string, string> }
export interface CompareRow {
  symbol: string; name: string | null; type: string | null; price: number | null; change_pct: number | null;
  ext_price: number | null; ext_change_pct: number | null; ext_session: ExtSession | null;
  [metric: string]: number | string | null;
}
export interface CompareFull { fields: string[]; rows: CompareRow[]; errors: Record<string, string>; pending: string[] }
export interface CompareHistory { period: string; start: string | null; series: Record<string, [string, number][]> }

export interface CompanyProfile {
  symbol: string; as_of: string; name?: string; summary?: string; quote_type?: string;
  sector?: string; industry?: string; country?: string; city?: string; state?: string; address?: string; zip?: string;
  website?: string; employees?: number; officers?: { name: string | null; title: string | null }[];
  ipo?: string; logo?: string; fund_family?: string; category?: string; suggested_peers: string[];
}
export interface Peers extends CompareResult {
  symbol: string; peers: string[]; custom: boolean; kind: "stock" | "fund"; category: string | null;
}

export interface FundHolding {
  symbol: string | null; name: string | null; weight_pct: number; /** null: no ticker lookup was tried (bonds, cash) */ us_listed: boolean | null;
  value_usd: number | null; country: string | null; kind: "stock" | "bond" | "other";
  maturity?: string | null; coupon_pct?: number | null; price: number | null; change_pct: number | null;
}
export interface FundHoldings {
  symbol: string; fund: boolean; source: "sec" | "yahoo" | null; as_of: string | null; filed: string | null;
  count: number; holdings: FundHolding[]; sectors: { sector: string; weight_pct: number }[];
  countries: { country: string; weight_pct: number }[]; asset_classes: Record<string, number>;
  bond_ratings: Record<string, number>; notes: string[]; errors: Record<string, string>;
}

export interface DividendHolding {
  symbol: string; name: string | null; qty: number; pays: boolean; frequency: string | null; rate: number;
  trailing_12m: number; last_ex_date: string | null; last_amount: number | null; irregular: boolean;
  next_ex_date_est: string | null; next_ex_date_announced: boolean; annual_income: number; yield_pct: number | null; yield_on_cost_pct: number | null;
  received_ytd: number; projected_rest_of_year: number;
  closed?: boolean;  // sold since: only this year's received ex-dates, no forward income
}
export interface Dividends {
  portfolio: string; year: number; as_of: string;
  totals: { annual_income: number; received: number; projected: number; year_total: number;
            yield_pct: number | null; yield_on_cost_pct: number | null; payers: number; positions: number };
  by_month: { month: number; received: number; projected: number }[];
  holdings: DividendHolding[];
}

export interface EarningsRow {
  symbol: string;
  last: { date: string | null; period?: string; quarter?: number; year?: number; epsActual?: number | null;
          epsEstimate?: number | null; epsSurprisePct?: number | null; revenueActual?: number | null } | null;
  next: { date: string; hour?: string | null; epsEstimate?: number | null; revenueEstimate?: number | null;
          quarter?: number; year?: number; status?: "awaiting"; note?: string } | null;
}

export interface ReturnBases {
  symbol: string; anchor: string; session: string;
  bases: Record<string, { date: string; close: number } | null>;
  last_close: { date: string; close: number } | null;
}

export interface RiskReport {
  portfolio: string; available: boolean; reason?: string; fully_priced?: boolean;
  as_of: string; lookback_days: number; benchmark: string; total_value: number;
  beta: number; beta_basis: string; volatility_pct: number; benchmark_volatility_pct: number; max_drawdown_pct: number;
  var: Record<"95" | "99", { var_pct: number; cvar_pct: number; var_value: number; cvar_value: number }>;
  // session_holdings: the book's Day P&L (shares held through that session); current_holdings: today's
  // holdings over it, when quotes of that session aren't available for every position.
  last_day: { date: string; return_pct: number | null; value: number; basis: "session_holdings" | "current_holdings"; exceeds_var_99: boolean };
  closes_from_quotes: { date: string; symbols: string[] } | null;
  positions: { symbol: string; weight_pct: number; risk_pct: number; beta: number; beta_basis: string; vol_pct: number; history_days: number; proxied: boolean }[];
  correlation: { symbols: string[]; matrix: (number | null)[][] };
  scenarios: { key: string; label: string; start: string | null; end: string | null; spy_pct: number; portfolio_pct: number; value: number; proxied: string[]; beta_basis?: string }[];
  factors: { from: string; to: string; days: number; r2: number; alpha_annual_pct: number;
             loadings: { factor: string; label: string; beta: number; t: number; beta_basis?: string }[] } | null;
}

export interface GrowthProfile {
  quarters: { period_end: string; revenue: number | null; revenue_yoy_pct: number | null; net_income: number | null;
              net_income_yoy_pct: number | null; gross_margin_pct: number | null; operating_margin_pct: number | null }[];
  years: { period_end: string; revenue: number | null; net_income: number | null }[];
  filed_cagr: Record<"revenue_3y" | "revenue_5y" | "net_income_3y" | "net_income_5y", number | null>;
  reported: Record<"revenue_yoy" | "revenue_q_yoy" | "revenue_3y" | "revenue_5y" | "eps_yoy" | "eps_q_yoy" | "eps_3y" | "eps_5y", number | null>;
  forward: { horizon: string; label: string; revenue: number | null; revenue_low: number | null; revenue_high: number | null;
             revenue_growth_pct: number | null; revenue_analysts: number | null; eps: number | null; eps_low: number | null;
             eps_high: number | null; year_ago_eps: number | null; eps_growth_pct: number | null; eps_analysts: number | null;
             index_eps_growth_pct: number | null }[];
  peg: number | null; price_cagr_3y: number | null; price_cagr_5y: number | null;
}

export interface Research {
  symbol: string; as_of: string; fund: boolean; price: number | null; errors: Record<string, string>;
  analysts: { count: number | null; rating: string | null; rating_mean: number | null;
              rating_source: "counts" | "yahoo" | null; target_count: number | null; target_mean: number | null;
              target_median: number | null; target_high: number | null; target_low: number | null; upside_pct?: number;
              trend: { period: string; strongBuy: number; buy: number; hold: number; sell: number; strongSell: number }[] } | null;
  estimates: { trend: Record<string, Record<string, number | null>> | null; revisions: Record<string, Record<string, number | null> & { revisions_consistent?: boolean; revisions_note?: string | null }> | null } | null;
  insiders: { since: string; buy_count: number; buy_value: number; buyers: number; sell_count: number; sell_value: number; sellers: number;
              recent: { date: string; name: string; code: string; kind: string; shares: number; price: number | null; value: number | null; derivative: boolean;
                        /** Shares left in the traded account (options left for a derivative), and that account's change over the whole day. */
                        held_after?: number | null; day_change_pct?: number | null }[] } | null;
  ownership: { institutions_pct: number | null; insiders_pct: number | null;
               top: { Holder: string; pctHeld: number | null; Shares: number | null; Value: number | null; pctChange: number | null; "Date Reported": string }[] };
  short_interest: { shares_short: number | null; prior_month: number | null; pct_float: number | null; days_to_cover: number | null; as_of: string | null; change_pct?: number };
  valuation: { key: string; label: string; current: number | null; min: number; p25: number; median: number; p75: number; max: number;
               percentile: number | null; points: number }[] | null;
  quality: { piotroski: { available: boolean; reason?: string; score: number; out_of: number; label: string; fiscal_years: string[];
                          tests: { test: string; group: string; pass: boolean | null }[] };
             altman: { available: boolean; reason?: string; z?: number; zone?: string; caveat?: string | null; parts: Record<string, number | null> } } | null;
  growth: GrowthProfile | null;
  news: { ts: string; headline: string; source: string; url: string; tone: { score: number; label: string }; about: boolean }[];
  // Tone counts only the `considered` items that name the company, out of `total` listed.
  news_tone: { positive: number; neutral: number; negative: number; considered: number; total: number };
}

export interface EconEvent { date: string; time_et: string | null; event: string; actual: string | null; consensus: string | null; previous: string | null }

/** The brief's and Coming up's macro section: the week's FOMC decision, the last session's major prints and the next two trading days' releases. */
export interface MacroBrief {
  fed_decision: (EconEvent & { change_bp: number | null; text: string }) | null;
  released: (EconEvent & { surprise: "in line" | "above" | "below" | null })[];
  upcoming: EconEvent[]; days: string[]; lines: string[];
}

export interface StockBreadth {
  /** Stocks counted, of the `universe` largest asked for: fewer when Yahoo gave no price for some (B-309). */
  count: number; universe: number; as_of: string | null; advancers: number; decliners: number; unchanged: number;
  above_50d: number; below_50d: number; pct_above_50d: number | null;
  above_200d: number; below_200d: number; pct_above_200d: number | null;
  new_highs: number; new_lows: number; pct_new_highs: number | null; pct_new_lows: number | null;
  highs: string[]; lows: string[];
}

export interface MarketNewsItem {
  ts: string;
  headline: string;
  source: string | null;
  url: string | null;
  summary: string | null;
}

export interface MarketNews {
  items: MarketNewsItem[];
  errors: Record<string, string>;
}

export interface MarketContext {
  as_of: string; periods: string[]; errors: Record<string, string>;
  /** The raw error text where it says more than `errors`' short reason (B-158). */
  error_details?: Record<string, string>;
  /** When the figures were put together (ET). */
  fetched_at?: string;
  gauges: { symbol: string; label: string; kind: string; last: number; as_of: string; change: number | null;
            returns: Record<string, number | null>; spark: number[];
            /** Time of `last`: the quote's, or for oil and gold their settle time (`settle`). */
            as_of_time?: string | null; settle?: boolean;
            /** A futures price after the last settle (overnight / after settle), apart from the session's 1D (B-016). */
            extended?: { label: string; price: number; at: string; session: string; change: number; change_pct: number } | null }[];
  sectors: { symbol: string; name: string; returns: Record<string, number | null>; above_50d: boolean; above_200d: boolean }[];
  breadth: { equal_vs_cap: Record<string, number | null>; small_vs_large: Record<string, number | null>;
             sectors_above_50d: number; sectors_above_200d: number; sectors: number; stocks: StockBreadth | null };
  // rating is null while partial: the missing readings can move the score a lot
  fear_greed: { score: number; rating: string | null; partial: boolean; components_used: number;
                components_total: number; missing: string[];
                components: { key: string; label: string; score: number; rating: string; detail: string }[] } | null;
  yield_curve: { as_of: string; spread_10y_2y: number | null; spread_10y_3m: number | null;
                 lines: { label: string; date: string; points: { tenor: string; yield: number | null }[] }[] } | null;
  calendar: { fomc: { date: string; days: string; month: string; projections: boolean }[];
              events: EconEvent[]; all_events: EconEvent[]; all_count: number;
              warning?: string | null } | null;
}

export interface ScreenerStatus {
  built: boolean; building: boolean; progress: string | null; fiscal_year?: number; companies?: number;
  fiscal_years?: number[];  // the years the rows' annual figures are for; fiscal_year is the one most are on
  // waiting: while there's no universe, the build's stage and age, or how to start one (B-212)
  started_at?: string | null; waiting?: string | null;
  // the last build's failure and when, until one succeeds (B-257); skipped_frames: SEC frames a build went without
  last_error?: string | null; last_error_at?: string | null; skipped_frames?: string[];
  // companies whose last price fetch failed, and those of them without an earlier price either (B-309)
  prices_not_current?: number; prices_missing?: number;
  fundamentals_at?: string; prices_at?: string | null; fields: Record<string, { label: string; unit: "$" | "%" | "x"; period: "fy" | "quarter" | "ttm" | "mrq" | null }>;
}
export type ScreenRow = Record<string, number | string | boolean | null> & { symbol: string; name: string | null; exchange: string | null };
// excluded_no_ttm: rows dropped only for a quarter/TTM figure they lack (stale latest quarter or no TTM)
export interface ScreenResult {
  status: ScreenerStatus; matches: number; excluded_no_ttm?: number; rows: ScreenRow[];
  offset?: number; limit?: number; truncated?: boolean; symbols_not_matched?: string[];
}

export const api = {
  portfolios: () => get<PortfolioRef[]>("/api/portfolios"),
  sharePortfolio: (ref: string, username: string) =>
    send<{ portfolio: string; shared_with: string[] }>("PUT", `/api/portfolios/${enc(ref)}/shares/${enc(username)}`),
  unsharePortfolio: (ref: string, username: string) =>
    send<{ portfolio: string; shared_with: string[] }>("DELETE", `/api/portfolios/${enc(ref)}/shares/${enc(username)}`),
  portfolio: (name: string, lots = false) => get<Summary>(`/api/portfolios/${enc(name)}${lots ? "?lots=true" : ""}`),
  fundamentalSeries: (symbol: string, period: string) =>
    get<FundamentalSeries>(`/api/fundamental-series/${enc(symbol)}?period=${period}`),
  history: (symbol: string, period: string, interval: string, indicators: string[]) =>
    get<HistoryResponse>(
      `/api/history/${enc(symbol)}?period=${period}&interval=${interval}` +
        (indicators.length ? `&indicators=${indicators.join(",")}` : ""),
    ),
  fundamentals: (symbol: string) => get<Fundamentals>(`/api/fundamentals/${enc(symbol)}`),
  earningsHistory: (symbol: string) => get<EarningsHistory>(`/api/earnings/${enc(symbol)}`),
  financials: (symbol: string, period: "quarterly" | "annual") =>
    get<Financials>(`/api/financials/${enc(symbol)}?period=${period}&limit=8`),
  performance: (name: string, range: string) =>
    get<Performance>(`/api/portfolios/${enc(name)}/performance?range=${range}`),
  transactions: (name: string, includeDeleted = false, symbol?: string) => {
    const qs = new URLSearchParams();
    if (includeDeleted) qs.set("include_deleted", "true");
    if (symbol) qs.set("symbol", symbol);
    const q = qs.toString();
    return get<Txn[]>(`/api/portfolios/${enc(name)}/transactions${q ? `?${q}` : ""}`);
  },
  importInvesting: (body: { filename: string; content: string; portfolio?: string; opening_through?: string; dry_run: boolean }) =>
    send<ImportReport>("POST", "/api/import/investing", body),
  authStatus: () => get<AuthStatus>("/api/auth/status"),
  login: (creds: { username: string; password: string } | { token: string }) =>
    send<{ ok: boolean }>("POST", "/api/auth/login", creds),
  logout: () => send<{ ok: boolean }>("POST", "/api/auth/logout"),
  snapshotUrl: "/api/snapshot",
  restoreSnapshot: (doc: unknown, replace: boolean, dryRun: boolean) =>
    send<RestoreReport>("POST", `/api/snapshot/restore?replace=${replace}&dry_run=${dryRun}`, doc),
  setup: (body: { username: string; password: string; token?: string }) =>
    send<{ ok: boolean; account: { id: number; username: string } }>("POST", "/api/auth/setup", body),
  signup: (username: string, password: string) =>
    send<{ ok: boolean; account: { id: number; username: string } }>("POST", "/api/auth/signup", { username, password }),
  account: () => get<{ account: AccountInfo; via: string; keys: ApiKeyInfo[] }>("/api/account"),
  changePassword: (current_password: string, new_password: string) =>
    send<AccountInfo>("PUT", "/api/account/password", { current_password, new_password }),
  createKey: (name: string, expires_days?: number) => send<NewApiKey>("POST", "/api/account/keys", { name, expires_days }),
  revokeKey: (id: number) => send<ApiKeyInfo>("DELETE", `/api/account/keys/${id}`),
  editTransaction: (id: number, edit: TxnEdit) => send<TxnEditResult>("PATCH", `/api/transactions/${id}`, edit),
  addTransaction: (name: string, draft: TxnDraft) =>
    send<TxnResult>("POST", `/api/portfolios/${enc(name)}/transactions`, draft),
  deletePortfolio: (name: string, dryRun: boolean, confirm?: string) =>
    send<PortfolioDeletion>("DELETE", `/api/portfolios/${enc(name)}?dry_run=${dryRun}` +
      (confirm != null ? `&confirm=${enc(confirm)}` : "")),
  deleteTransaction: (id: number, dryRun: boolean) =>
    send<{ deleted: Txn; dry_run: boolean }>("DELETE", `/api/transactions/${id}?dry_run=${dryRun}`),
  watchlists: () => get<WatchlistSummary[]>("/api/watchlists"),
  watchlist: (name = "Watchlist") => get<{ watchlist: string; items: WatchItem[]; errors: Record<string, string> }>(`/api/watchlists/${enc(name)}`),
  watchAdd: (symbols: string[], note?: string, name = "Watchlist") =>
    send<{ added: string[]; already_present: string[] }>("POST", `/api/watchlists/${enc(name)}`, { symbols, note }),
  watchRemove: (symbol: string, name = "Watchlist") => send<unknown>("DELETE", `/api/watchlists/${enc(name)}/${enc(symbol)}`),
  profile: (symbol: string) => get<CompanyProfile>(`/api/profile/${enc(symbol)}`),
  holdings: (symbol: string) => get<FundHoldings>(`/api/holdings/${enc(symbol)}`),
  screenerStatus: () => get<ScreenerStatus>("/api/screener"),
  screen: (body: { filters: Record<string, (number | null)[]>; sort: string; descending: boolean; limit?: number; include_otc?: boolean; offset?: number; symbols?: string[] }) =>
    send<ScreenResult>("POST", "/api/screener", body),
  marketContext: () => get<MarketContext>("/api/market-context"),
  marketNews: (limit = 10) => get<MarketNews>(`/api/market-news?limit=${limit}`),
  research: (symbol: string) => get<Research>(`/api/research/${enc(symbol)}`),
  returnBases: (symbol: string) => get<ReturnBases>(`/api/returns/${enc(symbol)}`),
  peers: (symbol: string) => get<Peers>(`/api/peers/${enc(symbol)}`),
  valuation: (symbol: string) => get<DcfData>(`/api/valuation/${enc(symbol)}`),
  valuationModels: () => get<{ symbol: string; metric: DcfMetricKey; updated_at: string }[]>("/api/valuation"),
  saveValuation: (symbol: string, inputs: DcfInputs | null) =>
    send<{ saved: DcfSaved | null }>("PUT", `/api/valuation/${enc(symbol)}`, { inputs }),
  peerList: (symbol: string) => get<{ symbol: string; peers: string[]; custom: boolean }>(`/api/peers/${enc(symbol)}?metrics=false`),
  setPeers: (symbol: string, peers: string[] | null) => send<Peers>("PUT", `/api/peers/${enc(symbol)}`, { peers }),
  compare: (symbols: string[]) => get<CompareResult>(`/api/compare?symbols=${symbols.map(enc).join(",")}`),
  compareFull: (symbols: string[]) => get<CompareFull>(`/api/compare?full=true&symbols=${symbols.map(enc).join(",")}`),
  compareHistory: (symbols: string[], period: string) =>
    get<CompareHistory>(`/api/compare/history?period=${period}&symbols=${symbols.map(enc).join(",")}`),
  search: (q: string, limit = 8) => get<SearchHit[]>(`/api/search?q=${enc(q)}&limit=${limit}`),
  events: (daysAhead = 14, daysBack = 7, scope: { portfolio?: string; symbol?: string } = {}) => {
    const qs = new URLSearchParams({ days_ahead: String(daysAhead), days_back: String(daysBack) });
    if (scope.portfolio) qs.set("portfolio", scope.portfolio);
    if (scope.symbol) qs.set("symbol", scope.symbol);
    return get<{ as_of: string; upcoming: CalEvent[]; recent: CalEvent[]; macro?: MacroBrief }>(`/api/events?${qs}`);
  },
  alerts: (includeInactive = false) =>
    get<{ alerts: AlertRule[]; fired: FiredAlert[]; kinds: AlertKinds }>(
      `/api/alerts${includeInactive ? "?include_inactive=true" : ""}`),
  createAlert: (body: { symbol: string; kind: string; threshold: number; note?: string }) =>
    send<AlertRule>("POST", "/api/alerts", body),
  toggleAlert: (id: number, active: boolean) => send<AlertRule>("PATCH", `/api/alerts/${id}?active=${active}`),
  notes: (symbol?: string) => get<NoteItem[]>(`/api/notes${symbol ? `?symbol=${enc(symbol)}` : ""}`),
  addNote: (body: { symbol: string; text: string; kind: "thesis" | "note"; review_on?: string }) =>
    send<NoteItem>("POST", "/api/notes", body),
  updateNote: (id: number, body: { text?: string; review_on?: string; clear_review?: boolean; archived?: boolean }) =>
    send<NoteItem>("PATCH", `/api/notes/${id}`, body),
  watchlistFundamentals: (name = "Watchlist") =>
    get<{ symbols: string[]; pending: string[]; metrics: Record<string, Record<string, number | null>> }>(
      `/api/watchlists/${enc(name)}/fundamentals`),
  watchlistDividends: (name = "Watchlist") => get<Dividends>(`/api/watchlists/${enc(name)}/dividends`),
  watchlistEarnings: (name = "Watchlist") => get<{ as_of: string; rows: EarningsRow[] }>(`/api/watchlists/${enc(name)}/earnings`),
  portfolioFundamentals: (name: string) =>
    get<{ symbols: string[]; pending: string[]; metrics: Record<string, Record<string, number | null>> }>(
      `/api/portfolios/${enc(name)}/fundamentals`),
  earnings: (name: string) => get<{ portfolio: string; as_of: string; rows: EarningsRow[] }>(`/api/portfolios/${enc(name)}/earnings`),
  dividends: (name: string) => get<Dividends>(`/api/portfolios/${enc(name)}/dividends`),
  risk: (name: string) => get<RiskReport>(`/api/portfolios/${enc(name)}/risk`),
  exposure: (name: string) => get<Exposure>(`/api/portfolios/${enc(name)}/exposure`),
  notesDue: (name: string) => get<DueNote[]>(`/api/portfolios/${enc(name)}/notes-due`),
  drift: (name: string, level: string) => get<Drift>(`/api/portfolios/${enc(name)}/drift?level=${level}`),
  setTargets: (name: string, level: string, weights: Record<string, number>, dryRun: boolean) =>
    send<Drift>("PUT", `/api/portfolios/${enc(name)}/targets`, { level, weights, dry_run: dryRun }),
  simulate: (name: string, trades: SimTrade[]) => send<SimResult>("POST", `/api/portfolios/${enc(name)}/simulate`, { trades }),
  quotes: (symbols: string[]) =>
    get<{ quotes: Quote[]; errors: Record<string, string> }>(`/api/quotes?symbols=${symbols.map(enc).join(",")}`),
};
