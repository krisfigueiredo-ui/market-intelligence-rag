"use strict";

const state = {
  dashboard: null,
  leaderWindow: "weekly",
  newsFilter: "all",
  tradingViewTicker: "SPY",
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function safeHttpsUrl(value) {
  const raw = String(value || "").trim();
  if (!raw || raw === "#") return "";
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "https:" ? parsed.href : "";
  } catch (_) {
    return "";
  }
}

function articleLinkAttributes(value) {
  const href = safeHttpsUrl(value);
  return href
    ? `href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer"`
    : 'href="#news"';
}

function logoInitials(value) {
  const clean = String(value || "")
    .replace("-USD", "")
    .replace(/[^a-zA-Z0-9]+/g, " ")
    .trim();
  if (!clean) return "?";
  const words = clean.split(/\s+/);
  return (words.length > 1 ? words.slice(0, 2).map((word) => word[0]).join("") : clean.slice(0, 3)).toUpperCase();
}

function entityLogo(label, logoUrl, variant = "table") {
  const safeUrl = safeHttpsUrl(logoUrl);
  return `
    <span class="entity-logo entity-logo-${escapeHtml(variant)}" aria-hidden="true">
      <span class="entity-logo-fallback">${escapeHtml(logoInitials(label))}</span>
      ${safeUrl ? `<img data-logo src="${escapeHtml(safeUrl)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">` : ""}
    </span>`;
}

function companyLogo(row, variant = "table") {
  return entityLogo(row.ticker || row.name, row.logo_url, variant);
}

function publisherLogo(article, variant = "publisher") {
  return entityLogo(article.source, article.publisher_logo_url, variant);
}

function hydrateBrandImages(root = document) {
  $$('img[data-logo]', root).forEach((image) => {
    const mark = image.closest(".entity-logo");
    if (!mark || image.dataset.logoBound === "true") return;
    image.dataset.logoBound = "true";
    const settle = () => mark.classList.toggle("logo-loaded", image.naturalWidth > 0);
    if (image.complete) settle();
    else {
      image.addEventListener("load", settle, { once: true });
      image.addEventListener("error", settle, { once: true });
    }
  });
}

function articleCompanyBrands(article) {
  if (Array.isArray(article.company_brands) && article.company_brands.length) return article.company_brands;
  return (article.tickers || []).map((ticker) => ({ ticker, logo_url: "", domain: "" }));
}

function formatCurrency(value, compact = false) {
  const number = Number(value || 0);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    notation: compact ? "compact" : "standard",
    maximumFractionDigits: compact ? 1 : number < 10 ? 2 : 0,
  }).format(number);
}

function formatPrice(value) {
  const number = Number(value || 0);
  if (Math.abs(number) >= 1000) return formatCurrency(number, false);
  return new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 4 }).format(number);
}

function formatPct(value, digits = 2) {
  const number = Number(value || 0);
  return `${number > 0 ? "+" : ""}${number.toFixed(digits)}%`;
}

function signClass(value) {
  const number = Number(value || 0);
  return number > 0 ? "positive-text" : number < 0 ? "negative-text" : "neutral-text";
}

function relativeTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Recent";
  const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const payload = await response.json();
      detail = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail || payload);
    } catch (_) {
      // Keep the HTTP fallback.
    }
    throw new Error(detail);
  }
  return response.json();
}

function toast(title, message = "", type = "success") {
  const item = document.createElement("div");
  item.className = `toast ${type}`;
  item.innerHTML = `<i></i><div><strong>${escapeHtml(title)}</strong><span>${escapeHtml(message)}</span></div><button aria-label="Dismiss">×</button>`;
  $("button", item).addEventListener("click", () => item.remove());
  $("#toast-stack").append(item);
  setTimeout(() => item.remove(), 5200);
}

function setSection(sectionId, updateHash = true) {
  const target = document.getElementById(sectionId) || document.getElementById("command");
  $$(".dashboard-section").forEach((section) => section.classList.toggle("active", section === target));
  $$(".nav-link").forEach((link) => link.classList.toggle("active", link.dataset.section === target.id));
  if (updateHash) history.replaceState(null, "", `#${target.id}`);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderPlot(elementId, spec) {
  const element = document.getElementById(elementId);
  if (!element || !spec || !window.Plotly) return;
  const layout = { ...spec.layout, autosize: true };
  window.Plotly.react(element, spec.data, layout, { responsive: true, displayModeBar: false, scrollZoom: false });
}

function renderTickerTape(quotes) {
  const items = quotes.map((quote) => `
    <div class="ticker-item" title="${escapeHtml(quote.source)}">
      ${companyLogo(quote, "ticker")}
      <b>${escapeHtml(quote.ticker.replace("-USD", ""))}</b>
      <span>${formatPrice(quote.price)}</span>
      <em class="${signClass(quote.change_pct)}">${formatPct(quote.change_pct)}</em>
    </div>`).join("");
  $("#ticker-tape").innerHTML = `${items}${items}<span class="ticker-source">DELAYED / INDICATIVE</span>`;
  hydrateBrandImages($("#ticker-tape"));
}

function renderMode(payload) {
  const badge = $("#data-mode-badge");
  const isDemo = payload.data_mode === "demo";
  badge.textContent = isDemo ? "DEMO FALLBACK" : "LIVE / DELAYED DATA";
  badge.className = `mode-badge ${isDemo ? "demo" : "live"}`;
  $("#demo-banner").classList.toggle("hidden", !isDemo);
  const generated = new Date(payload.generated_at);
  $("#last-updated").textContent = Number.isNaN(generated.getTime())
    ? "Unavailable"
    : generated.toLocaleString("en-US", { timeZone: "America/New_York", month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit" });
  $("#market-data-date").textContent = payload.latest_market_data_date || "Unavailable";
}

function renderMetrics(payload) {
  const portfolio = payload.portfolio;
  const stats = payload.performance_statistics || {};
  $("#metric-value").textContent = formatCurrency(portfolio.portfolio_value);
  $("#metric-value-detail").textContent = `${portfolio.positions.length} tracked position${portfolio.positions.length === 1 ? "" : "s"}`;
  $("#metric-total-return").textContent = formatPct(portfolio.return_pct);
  $("#metric-total-return").className = signClass(portfolio.return_pct);
  $("#metric-annualized").textContent = formatPct(stats.annualized_return_pct);
  $("#metric-annualized").className = signClass(stats.annualized_return_pct);
  $("#metric-drawdown").textContent = formatPct(stats.max_drawdown_pct);
  $("#metric-drawdown").className = signClass(stats.max_drawdown_pct);
  $("#metric-weekly").textContent = formatCurrency(portfolio.settings.weekly_contribution);

  const score = payload.scorecard;
  $("#goal-alpha").textContent = formatPct(score.alpha_pct);
  $("#goal-alpha").className = signClass(score.alpha_pct);
  $("#goal-target").textContent = formatPct(score.target_alpha_pct);
  $("#goal-benchmark").textContent = formatPct(score.benchmark_return_pct);
  const status = $("#goal-status-pill");
  status.textContent = score.goal_status === "ahead" ? "Ahead of target" : "Below target";
  status.className = score.goal_status === "ahead" ? "positive-text" : "negative-text";

  const statValues = {
    "#stat-volatility": stats.annualized_volatility_pct,
    "#stat-max-drawdown": stats.max_drawdown_pct,
    "#stat-best-week": stats.best_week_pct,
    "#stat-worst-week": stats.worst_week_pct,
    "#stat-positive-weeks": stats.positive_weeks_pct,
  };
  Object.entries(statValues).forEach(([selector, value]) => {
    const element = $(selector);
    element.textContent = formatPct(value);
    if (!["#stat-volatility", "#stat-positive-weeks"].includes(selector)) element.className = signClass(value);
  });
}

function renderLeaders() {
  const payload = state.dashboard?.leaders;
  if (!payload) return;
  const rows = state.leaderWindow === "weekly" ? payload.diversified_weekly : payload.diversified_daily;
  $("#leaders-body").innerHTML = rows.map((row, index) => `
    <tr data-ticker="${escapeHtml(row.ticker)}">
      <td class="rank">${String(index + 1).padStart(2, "0")}</td>
      <td><div class="security-cell">${companyLogo(row)}<div><strong>${escapeHtml(row.ticker)}</strong><small>${escapeHtml(row.name)}</small></div></div></td>
      <td>${escapeHtml(row.sector)}</td>
      <td class="mono">${formatPrice(row.price)}</td>
      <td class="return-cell ${signClass(row.daily_return_pct)}">${formatPct(row.daily_return_pct)}</td>
      <td class="return-cell ${signClass(row.weekly_return_pct)}">${formatPct(row.weekly_return_pct)}</td>
      <td><span class="research-tag">SCREEN → DILIGENCE</span></td>
    </tr>`).join("");
  hydrateBrandImages($("#leaders-body"));
  $$("#leaders-body tr").forEach((row) => row.addEventListener("dblclick", () => loadTradingView(row.dataset.ticker)));
}

function renderCrypto(rows) {
  $("#crypto-grid").innerHTML = rows.map((row) => `
    <button class="crypto-card" data-tv-ticker="${escapeHtml(row.ticker)}" type="button">
      ${companyLogo(row, "crypto")}
      <span><span>${escapeHtml(row.name || row.ticker)}</span><strong>${formatPrice(row.price)}</strong></span>
      <span class="crypto-change ${signClass(row.change_pct)}">${formatPct(row.change_pct)}</span>
    </button>`).join("");
  hydrateBrandImages($("#crypto-grid"));
  $$(`[data-tv-ticker]`).forEach((button) => button.addEventListener("click", () => {
    loadTradingView(button.dataset.tvTicker);
    setSection("command");
  }));
}

function heatClass(value) {
  if (Number(value) > 0.35) return "leading";
  if (Number(value) < -0.35) return "lagging";
  return "";
}

function renderSectors(payload) {
  const sectors = Object.entries(payload.by_sector).map(([sector, rows]) => ({ sector, rows, leader: rows[0] || {} }));
  $("#sector-source").textContent = payload.is_demo ? "DEMO FALLBACK" : payload.source;
  $("#sector-heatmap").innerHTML = sectors.map(({ sector, leader }) => `
    <div class="sector-heat-tile ${heatClass(leader.weekly_return_pct)}">
      <span>${escapeHtml(sector)}</span>
      <strong class="${signClass(leader.weekly_return_pct)}">${formatPct(leader.weekly_return_pct)}</strong>
      <small>${escapeHtml(leader.ticker || "—")} · weekly leader</small>
    </div>`).join("");
  $("#sector-tables").innerHTML = sectors.map(({ sector, rows }) => `
    <article class="sector-card">
      <div class="sector-card-head"><h3>${escapeHtml(sector)}</h3><span>TOP ${rows.length} · 1 WEEK</span></div>
      <table class="data-table"><tbody>${rows.map((row, index) => `
        <tr><td class="rank">${index + 1}</td><td><div class="security-cell">${companyLogo(row)}<div><strong>${escapeHtml(row.ticker)}</strong><small>${escapeHtml(row.name)}</small></div></div></td><td class="mono">${formatPrice(row.price)}</td><td class="return-cell ${signClass(row.weekly_return_pct)}">${formatPct(row.weekly_return_pct)}</td></tr>`).join("")}</tbody></table>
    </article>`).join("");
  hydrateBrandImages($("#sector-tables"));
}

function renderPortfolio(portfolio) {
  $("#portfolio-mode").textContent = portfolio.is_demo ? "DEMO PORTFOLIO" : "LOCAL LEDGER";
  $("#positions-body").innerHTML = portfolio.positions.map((row) => `
    <tr>
      <td><div class="security-cell">${companyLogo(row)}<div><strong>${escapeHtml(row.ticker)}</strong><small>${escapeHtml(row.asset_type)}</small></div></div></td>
      <td class="mono">${Number(row.quantity).toLocaleString("en-US", { maximumFractionDigits: 8 })}</td>
      <td class="mono">${formatPrice(row.average_cost)}</td>
      <td class="mono">${formatPrice(row.price)}</td>
      <td class="mono">${formatCurrency(row.market_value)}</td>
      <td><span class="mono">${Number(row.weight_pct).toFixed(1)}%</span><div class="weight-bar"><i style="width:${Math.min(100, Number(row.weight_pct))}%"></i></div></td>
      <td class="return-cell ${signClass(row.day_change_pct)}">${formatPct(row.day_change_pct)}</td>
      <td class="return-cell ${signClass(row.unrealized_pl)}">${row.unrealized_pl >= 0 ? "+" : ""}${formatCurrency(row.unrealized_pl)}<br><small>${formatPct(row.return_pct)}</small></td>
    </tr>`).join("") || `<tr><td colspan="8"><p class="empty-state">No positions recorded yet. Add a transaction to begin tracking.</p></td></tr>`;
  hydrateBrandImages($("#positions-body"));
  const settings = portfolio.settings;
  $("#setting-weekly").value = settings.weekly_contribution;
  $("#setting-alpha").value = settings.target_alpha_pct;
  $("#setting-return").value = settings.projection_return_pct;
  $("#setting-benchmark").value = settings.benchmark;
}

function formatActivityDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-US", { year: "numeric", month: "short", day: "2-digit" });
}

function activityRows(transactions, compact = false) {
  const rows = [...(transactions || [])]
    .sort((left, right) => String(right.transacted_at).localeCompare(String(left.transacted_at)))
    .slice(0, compact ? 5 : 20);
  if (!rows.length) {
    const columns = compact ? 6 : 8;
    return `<tr><td colspan="${columns}"><p class="empty-state">No completed activity has been recorded.</p></td></tr>`;
  }
  return rows.map((row) => {
    const notional = Number(row.quantity || 0) * Number(row.price || 0) + Number(row.fees || 0);
    if (compact) return `
      <tr><td>${formatActivityDate(row.transacted_at)}</td><td><strong>${escapeHtml(row.ticker)}</strong></td><td>${escapeHtml(String(row.side).toUpperCase())}</td><td class="mono">${Number(row.quantity).toLocaleString("en-US", { maximumFractionDigits: 6 })}</td><td class="mono">${formatPrice(row.price)}</td><td class="mono">${formatCurrency(notional)}</td></tr>`;
    return `
      <tr><td>${formatActivityDate(row.transacted_at)}</td><td><strong>${escapeHtml(row.ticker)}</strong></td><td>${escapeHtml(String(row.asset_type).toUpperCase())}</td><td>${escapeHtml(String(row.side).toUpperCase())}</td><td class="mono">${Number(row.quantity).toLocaleString("en-US", { maximumFractionDigits: 6 })}</td><td class="mono">${formatPrice(row.price)}</td><td class="mono">${formatCurrency(row.fees || 0)}</td><td class="mono">${formatCurrency(notional)}</td></tr>`;
  }).join("");
}

function renderOperations(portfolio) {
  $("#recent-trades-body").innerHTML = activityRows(portfolio.transactions, true);
  $("#trades-body").innerHTML = activityRows(portfolio.transactions, false);
  const positions = portfolio.positions || [];
  const targetWeight = positions.length ? 100 / positions.length : 0;
  const decisions = positions.map((position) => {
    const weight = Number(position.weight_pct || 0);
    const deviation = weight - targetWeight;
    if (weight > Math.max(35, targetWeight * 1.5)) {
      return { code: "REVIEW", ticker: position.ticker, detail: `${weight.toFixed(1)}% weight exceeds the concentration review threshold.` };
    }
    if (Math.abs(deviation) > 8) {
      return { code: "MONITOR", ticker: position.ticker, detail: `${Math.abs(deviation).toFixed(1)} percentage points from an equal-weight reference.` };
    }
    return { code: "WITHIN BAND", ticker: position.ticker, detail: `${weight.toFixed(1)}% weight; no threshold-based action is indicated.` };
  });
  decisions.push({
    code: "CONTRIBUTION",
    ticker: "CASH PLAN",
    detail: `${formatCurrency(portfolio.settings.weekly_contribution)} weekly planning input; allocation remains a paper decision for user review.`,
  });
  const decisionHtml = decisions.map((decision) => `
    <div class="decision-row"><b>${escapeHtml(decision.code)}</b><div><strong>${escapeHtml(decision.ticker)}</strong><span>${escapeHtml(decision.detail)}</span></div></div>`).join("");
  $("#rebalance-decisions").innerHTML = decisionHtml;
  $("#rebalance-decisions-full").innerHTML = decisions.map((decision) => `
    <div class="decision-row"><b>${escapeHtml(decision.code)}</b><div><strong>${escapeHtml(decision.ticker)}</strong><span>${escapeHtml(decision.detail)}</span></div><time>${new Date().toISOString().slice(0, 10)}</time></div>`).join("");
  const settings = portfolio.settings;
  $("#assumption-summary").innerHTML = [
    ["Weekly contribution", formatCurrency(settings.weekly_contribution)],
    ["Benchmark", String(settings.benchmark)],
    ["Target alpha", formatPct(settings.target_alpha_pct)],
    ["Illustrative annual return", formatPct(settings.projection_return_pct)],
    ["Rebalance reference", "Equal-weight diagnostic"],
    ["Execution authority", "None · paper tracking only"],
  ].map(([label, value]) => `<div class="definition-row"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`).join("");
}

function renderScorecard(rows) {
  $("#scorecard-summary").innerHTML = rows.map((row) => `
    <article class="year-card ${row.status}">
      <div class="year-line"><strong>${escapeHtml(row.year)}</strong><span>${row.is_demo ? "DEMO YEAR" : row.status === "beat" ? "BEAT BENCHMARK" : "LAGGED BENCHMARK"}</span></div>
      <div class="year-metrics">
        <div><span>Portfolio</span><strong class="${signClass(row.portfolio_return_pct)}">${formatPct(row.portfolio_return_pct)}</strong></div>
        <div><span>S&amp;P 500</span><strong>${formatPct(row.benchmark_return_pct)}</strong></div>
        <div><span>Alpha</span><strong class="${signClass(row.alpha_pct)}">${formatPct(row.alpha_pct)}</strong></div>
      </div>
    </article>`).join("");
}

function renderNews(articles, positions = []) {
  const portfolioTickers = new Set(positions.map((row) => row.ticker));
  const filtered = articles.filter((article) => {
    if (state.newsFilter === "all") return true;
    if (state.newsFilter === "crypto") return article.tickers.some((ticker) => ticker.includes("-USD"));
    return article.tickers.some((ticker) => portfolioTickers.has(ticker));
  });
  $("#news-count").textContent = `${filtered.length} article${filtered.length === 1 ? "" : "s"}`;
  $("#news-grid").innerHTML = filtered.map((article) => {
    const brands = articleCompanyBrands(article);
    const domainLabel = article.publisher_domain || (String(article.source).includes("Northstar") ? "first-party demo feed" : "publisher supplied by feed");
    return `
    <a class="news-card" ${articleLinkAttributes(article.url)}>
      <div class="news-card-top">
        <span class="news-source-lockup">${publisherLogo(article)}<span class="news-source-copy"><strong>${escapeHtml(article.source)}</strong><small>${escapeHtml(domainLabel)}</small></span></span>
        <time>${relativeTime(article.published_at)}</time>
      </div>
      <h3>${escapeHtml(article.title)}</h3>
      <p>${escapeHtml(article.summary || "No publisher summary available. Open the source to review the full article.")}</p>
      <div class="news-tags"><span class="coverage-label">REFERENCED</span>${brands.map((brand) => `<span class="company-tag">${companyLogo(brand, "tag")}<b>${escapeHtml(brand.ticker)}</b></span>`).join("")}</div>
    </a>`;
  }).join("") || `<p class="empty-state">No articles match this filter.</p>`;
  $("#news-rail").innerHTML = articles.slice(0, 5).map((article) => {
    const brands = articleCompanyBrands(article);
    return `
    <a class="news-rail-item" ${articleLinkAttributes(article.url)}>
      <div class="news-meta"><span class="rail-source">${publisherLogo(article, "rail")}<b>${escapeHtml(article.source)}</b></span><time>${relativeTime(article.published_at)}</time></div>
      <h3>${escapeHtml(article.title)}</h3><p>${escapeHtml(article.summary || "Open source for details.")}</p>
      <span class="rail-coverage">${brands.slice(0, 4).map((brand) => `${companyLogo(brand, "micro")}<b>${escapeHtml(brand.ticker)}</b>`).join("")}</span>
    </a>`;
  }).join("");
  hydrateBrandImages($("#news-grid"));
  hydrateBrandImages($("#news-rail"));
}

function renderSources(sources) {
  $("#source-ledger").innerHTML = sources.map((source) => `
    <div class="source-ledger-row"><strong>${escapeHtml(source.label)}</strong><span>${escapeHtml(source.source)}</span><span>${escapeHtml(source.caveat)}</span></div>`).join("");
}

function tradingViewSymbol(ticker) {
  const map = {
    SPY: "AMEX:SPY", QQQ: "NASDAQ:QQQ", DIA: "AMEX:DIA", IWM: "AMEX:IWM",
    "BTC-USD": "BITSTAMP:BTCUSD", "ETH-USD": "COINBASE:ETHUSD", "SOL-USD": "COINBASE:SOLUSD",
    XOM: "NYSE:XOM", JPM: "NYSE:JPM", LLY: "NYSE:LLY", GE: "NYSE:GE", GS: "NYSE:GS",
  };
  return map[ticker] || `NASDAQ:${ticker}`;
}

function loadTradingView(ticker = "SPY") {
  state.tradingViewTicker = ticker.toUpperCase();
  $("#tv-heading").textContent = `${state.tradingViewTicker} · TradingView`;
  const container = $("#tradingview-widget");
  container.innerHTML = `<div class="tradingview-widget-container__widget" style="height:100%;width:100%"></div>`;
  const script = document.createElement("script");
  script.type = "text/javascript";
  script.src = "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
  script.async = true;
  script.textContent = JSON.stringify({
    autosize: true,
    symbol: tradingViewSymbol(state.tradingViewTicker),
    interval: "D",
    timezone: "America/New_York",
    theme: "dark",
    style: "1",
    locale: "en",
    backgroundColor: "rgba(17, 19, 21, 1)",
    gridColor: "rgba(165, 174, 184, 0.10)",
    hide_side_toolbar: false,
    allow_symbol_change: true,
    calendar: false,
    support_host: "https://www.tradingview.com",
  });
  container.append(script);
}

function renderDashboard(payload) {
  state.dashboard = payload;
  renderMode(payload);
  renderTickerTape(payload.ticker_tape);
  renderMetrics(payload);
  renderLeaders();
  renderCrypto(payload.crypto);
  renderSectors(payload.leaders);
  renderPortfolio(payload.portfolio);
  renderOperations(payload.portfolio);
  renderScorecard(payload.scorecard.rows);
  renderNews(payload.news, payload.portfolio.positions);
  renderSources(payload.sources);
  renderPlot("performance-chart", payload.charts.performance);
  renderPlot("weekly-returns-chart", payload.charts.weekly_returns);
  renderPlot("drawdown-chart", payload.charts.drawdown);
  renderPlot("allocation-chart", payload.charts.allocation);
  renderPlot("projection-chart", payload.charts.projection);
  renderPlot("scorecard-chart", payload.charts.scorecard);
  loadTradingView(state.tradingViewTicker);
}

async function refreshDashboard(showToast = false) {
  const button = $("#refresh-btn");
  button.disabled = true;
  button.textContent = "Refreshing…";
  try {
    const payload = await api("/api/dashboard");
    renderDashboard(payload);
    if (showToast) toast("Dashboard refreshed", payload.data_mode === "demo" ? "Demo fallback is active." : "Latest available feeds loaded.");
  } catch (error) {
    toast("Dashboard could not load", error.message, "error");
    throw error;
  } finally {
    button.disabled = false;
    button.textContent = "Refresh data";
  }
}

function markdownToSafeHtml(markdown) {
  return escapeHtml(markdown)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/^### (.+)$/gm, "<strong>$1</strong>")
    .replace(/^## (.+)$/gm, "<strong>$1</strong>")
    .replace(/^# (.+)$/gm, "<strong>$1</strong>")
    .replace(/\n/g, "<br>");
}

function appendAgentMessage(role, content, loading = false) {
  const item = document.createElement("div");
  item.className = `agent-message ${role === "YOU" ? "user-message" : "system-message"}`;
  item.innerHTML = `<span class="message-role">${escapeHtml(role)}</span><p>${loading ? '<span class="typing-dots"><i></i><i></i><i></i></span>' : markdownToSafeHtml(content)}</p>`;
  $("#agent-transcript").append(item);
  $("#agent-transcript").scrollTop = $("#agent-transcript").scrollHeight;
  return item;
}

function renderEvidence(sources) {
  $("#evidence-ledger").innerHTML = sources.map((source) => `
    <a class="evidence-item" href="${escapeHtml(source.url || "#")}" target="_blank" rel="noopener noreferrer">
      <strong>[${escapeHtml(source.id)}] ${escapeHtml(source.title)}</strong>
      <span>${escapeHtml(source.source)} · ${relativeTime(source.published_at)} · score ${Number(source.score).toFixed(3)}</span>
    </a>`).join("") || `<p class="empty-state">No supporting evidence was returned.</p>`;
}

function setupInteractions() {
  $$(".nav-link").forEach((link) => link.addEventListener("click", (event) => {
    event.preventDefault();
    setSection(link.dataset.section);
  }));
  $$(`[data-open-section]`).forEach((button) => button.addEventListener("click", () => setSection(button.dataset.openSection)));
  $$(`[data-dismiss]`).forEach((button) => button.addEventListener("click", () => document.getElementById(button.dataset.dismiss)?.classList.add("hidden")));
  $$(`[data-open-modal]`).forEach((button) => button.addEventListener("click", () => document.getElementById(button.dataset.openModal)?.showModal()));
  $$(`[data-close-modal]`).forEach((button) => button.addEventListener("click", () => document.getElementById(button.dataset.closeModal)?.close()));
  $$("[data-leader-window]").forEach((button) => button.addEventListener("click", () => {
    state.leaderWindow = button.dataset.leaderWindow;
    $$("[data-leader-window]").forEach((item) => item.classList.toggle("active", item === button));
    renderLeaders();
  }));
  $$(`[data-news-filter]`).forEach((button) => button.addEventListener("click", () => {
    state.newsFilter = button.dataset.newsFilter;
    $$(`[data-news-filter]`).forEach((item) => item.classList.toggle("active", item === button));
    if (state.dashboard) renderNews(state.dashboard.news, state.dashboard.portfolio.positions);
  }));

  $("#refresh-btn").addEventListener("click", () => refreshDashboard(true));
  $("#ticker-search").addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    const ticker = event.currentTarget.value.trim().toUpperCase();
    if (!ticker) return;
    loadTradingView(ticker);
    setSection("command");
    event.currentTarget.blur();
    toast("TradingView updated", `${ticker} opened in the technical workspace.`);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      event.preventDefault();
      $("#ticker-search").focus();
    }
  });

  $("#settings-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await api("/api/settings", { method: "PUT", body: JSON.stringify({
        weekly_contribution: Number(data.weekly_contribution),
        target_alpha_pct: Number(data.target_alpha_pct),
        projection_return_pct: Number(data.projection_return_pct),
        benchmark: String(data.benchmark).toUpperCase(),
      }) });
      await refreshDashboard();
      toast("Planning assumptions saved", "Projection and benchmark views were recalculated.");
    } catch (error) { toast("Settings were not saved", error.message, "error"); }
  });

  const transactionDate = $("#transaction-form [name='transacted_at']");
  const now = new Date(Date.now() - new Date().getTimezoneOffset() * 60_000);
  transactionDate.value = now.toISOString().slice(0, 16);
  $("#transaction-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    try {
      await api("/api/portfolio/transactions", { method: "POST", body: JSON.stringify({
        ticker: data.ticker,
        asset_type: data.asset_type,
        side: data.side,
        quantity: Number(data.quantity),
        price: Number(data.price),
        fees: Number(data.fees || 0),
        transacted_at: new Date(data.transacted_at).toISOString(),
        notes: data.notes || "",
      }) });
      $("#transaction-modal").close();
      form.reset();
      transactionDate.value = now.toISOString().slice(0, 16);
      await refreshDashboard();
      toast("Activity recorded", "Your local portfolio ledger has been updated.");
    } catch (error) { toast("Activity was not recorded", error.message, "error"); }
  });

  $("#refresh-index-btn").addEventListener("click", async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    button.textContent = "Indexing evidence…";
    try {
      const tickers = state.dashboard?.portfolio.positions.map((row) => row.ticker) || [];
      const result = await api("/api/agent/refresh-index", { method: "POST", body: JSON.stringify({ tickers }) });
      toast("Research index refreshed", `${result.indexed} source item${result.indexed === 1 ? "" : "s"} indexed.`);
    } catch (error) { toast("Research index failed", error.message, "error"); }
    finally { button.disabled = false; button.textContent = "Refresh evidence index"; }
  });

  $("#agent-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = $("#agent-question").value.trim();
    if (!question) return;
    const mode = $("input[name='agent_mode']:checked").value;
    appendAgentMessage("YOU", question);
    $("#agent-question").value = "";
    const loading = appendAgentMessage("NORTHSTAR", "", true);
    try {
      const result = await api("/api/agent/ask", { method: "POST", body: JSON.stringify({ question, mode, top_k: 6 }) });
      loading.remove();
      appendAgentMessage("NORTHSTAR", `${result.answer}\n\n_${result.disclaimer}_`);
      renderEvidence(result.sources);
      $("#agent-model-label").textContent = `${result.model} · ${result.sources.length} cited source${result.sources.length === 1 ? "" : "s"}`;
    } catch (error) {
      loading.remove();
      appendAgentMessage("NORTHSTAR", `I could not complete this research request: ${error.message}`);
      toast("Research request failed", error.message, "error");
    }
  });

  $("#export-btn").addEventListener("click", () => {
    if (!state.dashboard) return;
    const blob = new Blob([JSON.stringify(state.dashboard, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `northstar-snapshot-${new Date().toISOString().slice(0, 10)}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
    toast("Snapshot exported", "A source-aware JSON snapshot was downloaded.");
  });
}

function startClock() {
  const tick = () => {
    const formatter = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
    $("#market-clock").textContent = formatter.format(new Date());
  };
  tick();
  setInterval(tick, 1000);
}

async function init() {
  setupInteractions();
  startClock();
  setSection(location.hash.slice(1) || "command", false);
  try {
    await refreshDashboard();
  } catch (_) {
    // The toast already explains the failure; keep the shell available.
  } finally {
    $("#loading-screen").classList.add("loaded");
  }
}

window.addEventListener("DOMContentLoaded", init);
