import { useEffect, useState } from "react";
import { fetchBacktest, fetchPortfolios, fetchReturns, fetchRisk } from "./api.js";
import { BacktestChart, CumulativeChart, MethodComparison, ReturnsHistogram } from "./charts.jsx";
import { pct, worstMethod } from "./format.js";

const CONFIDENCES = [0.95, 0.975, 0.99];

export default function App() {
  const [portfolios, setPortfolios] = useState([]);
  const [name, setName] = useState("");
  const [confidence, setConfidence] = useState(0.99);
  const [returns, setReturns] = useState(null);
  const [risk, setRisk] = useState(null);
  const [backtest, setBacktest] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchPortfolios()
      .then((list) => {
        setPortfolios(list);
        if (list.length) setName(list[0].name);
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!name) return undefined;
    let cancelled = false;
    setLoading(true);
    setError("");
    Promise.all([fetchReturns(name), fetchRisk(name, confidence), fetchBacktest(name, confidence)])
      .then(([r, k, b]) => {
        if (cancelled) return;
        setReturns(r);
        setRisk(k);
        setBacktest(b);
      })
      .catch((e) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [name, confidence]);

  const historical = risk?.methods.find((m) => m.method === "Historical");
  const worst = risk ? worstMethod(risk.methods) : null;

  return (
    <main className="page">
      <header>
        <h1>Risk Analytics Dashboard</h1>
        <p className="sub">Value at Risk and Expected Shortfall by five methods</p>
      </header>

      <section className="controls">
        <label>
          Portfolio
          <select value={name} onChange={(e) => setName(e.target.value)}>
            {portfolios.map((p) => (
              <option key={p.name} value={p.name}>{p.name}</option>
            ))}
          </select>
        </label>
        <label>
          Confidence
          <select value={confidence} onChange={(e) => setConfidence(Number(e.target.value))}>
            {CONFIDENCES.map((c) => (
              <option key={c} value={c}>{pct(c, 1)}</option>
            ))}
          </select>
        </label>
      </section>

      {error && <p className="error" role="alert">{error}</p>}
      {loading && !error && <p className="muted">Loading...</p>}

      {risk && !error && (
        <>
          <section className="cards">
            <div className="card"><span>Historical VaR</span><strong>{historical ? pct(historical.var) : "n/a"}</strong></div>
            <div className="card"><span>Historical ES</span><strong>{historical ? pct(historical.es) : "n/a"}</strong></div>
            <div className="card"><span>Annual volatility</span><strong>{pct(risk.stats.volatility_annual, 1)}</strong></div>
            <div className="card"><span>Worst day</span><strong>{pct(risk.stats.worst_day)}</strong></div>
            <div className="card"><span>Excess kurtosis</span><strong>{risk.stats.excess_kurtosis.toFixed(2)}</strong></div>
          </section>

          <p className="note">{risk.description}. Heaviest tail estimate: {worst?.method} (ES {worst ? pct(worst.es) : "n/a"}).</p>

          <section className="grid">
            <div className="panel">
              <h2>Distribution of daily returns</h2>
              <ReturnsHistogram returns={returns?.returns} varValue={historical?.var ?? 0} esValue={historical?.es ?? 0} />
            </div>
            <div className="panel">
              <h2>Cumulative return</h2>
              <CumulativeChart dates={returns?.dates} cumulative={returns?.cumulative} />
            </div>
            <div className="panel">
              <h2>VaR and ES by method</h2>
              <MethodComparison methods={risk.methods} />
              <p className="legend"><span className="dot dot-var" /> VaR <span className="dot dot-es" /> ES</p>
              {risk.skipped?.length > 0 && (
                <p className="note">
                  Not shown: {risk.skipped.map((s) => `${s.method} (${s.reason})`).join("; ")}.
                </p>
              )}
            </div>
            <div className="panel">
              <h2>Backtest: rolling 250 day historical VaR</h2>
              {backtest && (
                <>
                  <BacktestChart dates={backtest.dates} returns={backtest.returns} varSeries={backtest.var_series} flags={backtest.exception_flags} />
                  <p className="note">
                    {backtest.exceptions} exceptions against {backtest.expected_exceptions.toFixed(1)} expected. Kupiec p value {backtest.kupiec.p_value.toFixed(3)}: {backtest.kupiec.reject_model ? "model rejected" : "model not rejected"}.
                  </p>
                </>
              )}
            </div>
          </section>
        </>
      )}
    </main>
  );
}
