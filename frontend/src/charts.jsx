import { useEffect, useRef } from "react";
import * as d3 from "d3";
import { pct } from "./format.js";

const M = { top: 16, right: 20, bottom: 36, left: 56 };

function useChart(draw, deps) {
  const ref = useRef(null);
  const drawRef = useRef(draw);
  drawRef.current = draw;

  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    let lastWidth = -1;
    const render = () => {
      const width = el.clientWidth || 640;
      if (width === lastWidth) return;
      lastWidth = width;
      const height = 280;
      const svg = d3.select(el).selectAll("svg").data([null]).join("svg");
      svg.attr("viewBox", `0 0 ${width} ${height}`).attr("width", "100%").attr("height", height);
      svg.selectAll("*").remove();
      drawRef.current(svg, width - M.left - M.right, height - M.top - M.bottom);
    };
    render();
    // Redraw when the panel changes width, so axes and labels keep their size.
    if (typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(render);
    observer.observe(el);
    return () => observer.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  return ref;
}

const axisStyle = (g) => g.selectAll("text").attr("class", "axis-text");

/** Histogram of daily returns with vertical lines for VaR and ES. */
export function ReturnsHistogram({ returns, varValue, esValue }) {
  const ref = useChart(
    (svg, w, h) => {
      if (!returns?.length) return;
      const g = svg.append("g").attr("transform", `translate(${M.left},${M.top})`);
      const x = d3.scaleLinear().domain(d3.extent(returns)).nice().range([0, w]);
      const bins = d3.bin().domain(x.domain()).thresholds(40)(returns);
      const y = d3.scaleLinear().domain([0, d3.max(bins, (b) => b.length)]).nice().range([h, 0]);
      g.selectAll("rect")
        .data(bins)
        .join("rect")
        .attr("x", (b) => x(b.x0) + 1)
        .attr("width", (b) => Math.max(0, x(b.x1) - x(b.x0) - 1))
        .attr("y", (b) => y(b.length))
        .attr("height", (b) => h - y(b.length))
        .attr("class", (b) => (b.x1 <= -varValue ? "bar bar-tail" : "bar"));
      const mark = (value, cls, label, side) => {
        g.append("line").attr("x1", x(-value)).attr("x2", x(-value)).attr("y1", 0).attr("y2", h).attr("class", cls);
        g.append("text")
          .attr("x", x(-value) + (side === "right" ? 5 : -5))
          .attr("y", side === "right" ? 14 : 28)
          .attr("text-anchor", side === "right" ? "start" : "end")
          .attr("class", `label ${cls}-text`)
          .text(label);
      };
      mark(varValue, "line-var", `VaR ${pct(varValue)}`, "right");
      mark(esValue, "line-es", `ES ${pct(esValue)}`, "left");
      g.append("g").attr("transform", `translate(0,${h})`).call(d3.axisBottom(x).ticks(8).tickFormat((d) => pct(d, 1))).call(axisStyle);
      g.append("g").call(d3.axisLeft(y).ticks(5)).call(axisStyle);
    },
    [returns, varValue, esValue]
  );
  return <div ref={ref} className="chart" role="img" aria-label="Histogram of daily returns with VaR and ES" />;
}

/** Cumulative return line chart. */
export function CumulativeChart({ dates, cumulative }) {
  const ref = useChart(
    (svg, w, h) => {
      if (!dates?.length) return;
      const g = svg.append("g").attr("transform", `translate(${M.left},${M.top})`);
      const parsed = dates.map((d) => new Date(d));
      const x = d3.scaleTime().domain(d3.extent(parsed)).range([0, w]);
      const y = d3.scaleLinear().domain(d3.extent(cumulative)).nice().range([h, 0]);
      const line = d3.line().x((_, i) => x(parsed[i])).y((d) => y(d));
      g.append("path").datum(cumulative).attr("class", "series").attr("d", line);
      g.append("g").attr("transform", `translate(0,${h})`).call(d3.axisBottom(x).ticks(6)).call(axisStyle);
      g.append("g").call(d3.axisLeft(y).ticks(5).tickFormat((d) => pct(d, 0))).call(axisStyle);
    },
    [dates, cumulative]
  );
  return <div ref={ref} className="chart" role="img" aria-label="Cumulative portfolio return" />;
}

/** Grouped bars comparing VaR and ES across methods. */
export function MethodComparison({ methods }) {
  const ref = useChart(
    (svg, w, h) => {
      if (!methods?.length) return;
      const g = svg.append("g").attr("transform", `translate(${M.left},${M.top})`);
      const x0 = d3.scaleBand().domain(methods.map((m) => m.method)).range([0, w]).padding(0.25);
      const x1 = d3.scaleBand().domain(["var", "es"]).range([0, x0.bandwidth()]).padding(0.08);
      const y = d3.scaleLinear().domain([0, d3.max(methods, (m) => m.es)]).nice().range([h, 0]);
      const group = g.selectAll("g.group").data(methods).join("g").attr("class", "group").attr("transform", (m) => `translate(${x0(m.method)},0)`);
      group.selectAll("rect").data((m) => [["var", m.var], ["es", m.es]]).join("rect")
        .attr("x", (d) => x1(d[0])).attr("width", x1.bandwidth())
        .attr("y", (d) => y(d[1])).attr("height", (d) => h - y(d[1]))
        .attr("class", (d) => (d[0] === "var" ? "bar-var" : "bar-es"));
      g.append("g").attr("transform", `translate(0,${h})`).call(d3.axisBottom(x0)).call(axisStyle);
      g.append("g").call(d3.axisLeft(y).ticks(5).tickFormat((d) => pct(d, 1))).call(axisStyle);
    },
    [methods]
  );
  return <div ref={ref} className="chart" role="img" aria-label="VaR and ES by method" />;
}

/** Backtest chart: actual losses against the rolling VaR line, exceptions in red. */
export function BacktestChart({ dates, returns, varSeries, flags }) {
  const ref = useChart(
    (svg, w, h) => {
      if (!dates?.length) return;
      const g = svg.append("g").attr("transform", `translate(${M.left},${M.top})`);
      const parsed = dates.map((d) => new Date(d));
      const losses = returns.map((r) => -r);
      const x = d3.scaleTime().domain(d3.extent(parsed)).range([0, w]);
      const y = d3.scaleLinear().domain(d3.extent([...losses, ...varSeries])).nice().range([h, 0]);
      g.append("path").datum(losses).attr("class", "series-light")
        .attr("d", d3.line().x((_, i) => x(parsed[i])).y((d) => y(d)));
      g.append("path").datum(varSeries).attr("class", "series")
        .attr("d", d3.line().x((_, i) => x(parsed[i])).y((d) => y(d)));
      g.selectAll("circle").data(flags.map((f, i) => (f ? i : -1)).filter((i) => i >= 0))
        .join("circle").attr("cx", (i) => x(parsed[i])).attr("cy", (i) => y(losses[i])).attr("r", 4).attr("class", "exception");
      g.append("g").attr("transform", `translate(0,${h})`).call(d3.axisBottom(x).ticks(6)).call(axisStyle);
      g.append("g").call(d3.axisLeft(y).ticks(5).tickFormat((d) => pct(d, 1))).call(axisStyle);
    },
    [dates, returns, varSeries, flags]
  );
  return <div ref={ref} className="chart" role="img" aria-label="Backtest of rolling VaR with exceptions" />;
}
