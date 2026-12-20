const BASE = import.meta.env.VITE_API_URL || "";

async function get(path) {
  const response = await fetch(`${BASE}${path}`);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.error || `Request failed with status ${response.status}`);
  }
  return response.json();
}

export const fetchPortfolios = () => get("/api/portfolios");
export const portfolioPath = (name) => `/api/portfolios/${encodeURIComponent(name)}`;

export const fetchReturns = (name) => get(`${portfolioPath(name)}/returns`);
export const fetchRisk = (name, confidence) =>
  get(`${portfolioPath(name)}/risk?confidence=${confidence}`);
export const fetchBacktest = (name, confidence) =>
  get(`${portfolioPath(name)}/backtest?confidence=${confidence}&window=250`);
