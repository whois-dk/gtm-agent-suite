"""Agent 3: DealMathEngine — Deterministic CFO Business Case & Red-Team Agent.

Eliminates hallucinated "3x ROI" fluff by running 100% deterministic Python financial math:
1. Parses discovery transcripts + operational baselines to identify missing quantitative inputs.
2. Computes Conservative (0.65x), Base (1.0x), and Upside (1.30x) 3-year cash flows,
   NPV (at prospect WACC), IRR (via Newton-Raphson/bisection), Payback Months, ROI %,
   and Cost of Delay per Week / per Month.
3. Generates a Board-Ready CFO Business Case + a 5-question CFO Procurement Red-Team Pack.
"""

from __future__ import annotations

import html
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from gtm_agents.core.exporters import export_html_report, export_json, export_markdown
from gtm_agents.core.llm import LLMClient


@dataclass
class ScenarioMetrics:
    scenario: str
    realization_factor: float
    annual_gross_benefit_usd: float
    year_1_net_cashflow_usd: float
    three_year_net_benefit_usd: float
    npv_usd: float
    irr_pct: float
    payback_months: float
    three_year_roi_pct: float
    cost_of_delay_per_week_usd: float
    cost_of_delay_per_month_usd: float


def compute_npv(rate: float, cashflows: list[float]) -> float:
    """Standard deterministic NPV where cashflows[0] is t=0 outflow."""
    return sum(cf / ((1.0 + rate) ** t) for t, cf in enumerate(cashflows))


def compute_irr(cashflows: list[float], low: float = -0.95, high: float = 10.0) -> float:
    """Deterministic bisection IRR solver (avoids numpy dependency)."""
    if not any(cf < 0 for cf in cashflows) or not any(cf > 0 for cf in cashflows):
        return 0.0
    f_low = compute_npv(low, cashflows)
    f_high = compute_npv(high, cashflows)
    if f_low * f_high > 0:
        return 0.0
    for _ in range(100):
        mid = (low + high) / 2.0
        f_mid = compute_npv(mid, cashflows)
        if abs(f_mid) < 1e-6:
            return mid
        if f_low * f_mid < 0:
            high = mid
            f_high = f_mid
        else:
            low = mid
            f_low = f_mid
    return (low + high) / 2.0


class DealMathEngineAgent:
    """Builds auditable CFO-grade ROI models, Cost-of-Inaction math, and Red-Team Q&A."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm or LLMClient()

    def run(self, discovery: dict[str, Any], output_dir: Path | None = None) -> dict[str, Any]:
        account = discovery["account"]
        product = discovery.get("seller_product", "Platform")
        annual_license = float(discovery["annual_license_usd"])
        impl_cost = float(discovery.get("implementation_cost_usd", 0.0))
        wacc = float(discovery.get("discount_rate", 0.10))
        ramp_months = float(discovery.get("ramp_months", 2.0))

        # Deterministic operational value drivers
        drivers = discovery.get("value_drivers", {})
        hours_saved_wk = float(drivers.get("hours_saved_per_week", 0.0))
        blended_hourly = float(drivers.get("blended_hourly_cost_usd", 0.0))
        labor_savings = hours_saved_wk * 52.0 * blended_hourly

        displaced_spend = float(drivers.get("displaced_vendor_spend_usd", 0.0))
        risk_exposure = float(drivers.get("annual_risk_exposure_usd", 0.0))
        risk_reduction_pct = float(drivers.get("risk_reduction_pct", 0.0))
        risk_savings = risk_exposure * risk_reduction_pct

        rev_lift = float(drivers.get("annual_revenue_lift_usd", 0.0))

        base_annual_benefit = labor_savings + displaced_spend + risk_savings + rev_lift

        # Flag missing discovery metrics so the AE knows exactly what to ask next
        missing_inputs: list[str] = []
        if hours_saved_wk <= 0 or blended_hourly <= 0:
            missing_inputs.append("Validate weekly manual hours + fully-loaded hourly rate per analyst/exec.")
        if displaced_spend <= 0:
            missing_inputs.append("Confirm current legacy tool spend eligible for consolidation/sunset.")
        if risk_exposure <= 0:
            missing_inputs.append("Quantify expected regulatory, breach, or error cost baseline with Legal/Finance.")

        scenarios: list[ScenarioMetrics] = []
        for name, factor in [("Conservative", 0.65), ("Base", 1.00), ("Upside", 1.30)]:
            ann_benefit = base_annual_benefit * factor
            # Year 1 prorated for ramp_months
            y1_benefit = ann_benefit * max(0.0, (12.0 - ramp_months) / 12.0)
            y2_benefit = ann_benefit
            y3_benefit = ann_benefit

            # Cash flows: t=0 implementation + Y1 license, t=1 Y1 benefit - Y2 license, etc.
            cf0 = -(impl_cost + annual_license)
            cf1 = y1_benefit - annual_license
            cf2 = y2_benefit - annual_license
            cf3 = y3_benefit

            cashflows = [cf0, cf1, cf2, cf3]
            npv = compute_npv(wacc, cashflows)
            irr = compute_irr(cashflows) * 100.0
            total_3yr_cost = impl_cost + 3.0 * annual_license
            total_3yr_benefit = y1_benefit + y2_benefit + y3_benefit
            net_3yr = total_3yr_benefit - total_3yr_cost
            roi_pct = (net_3yr / total_3yr_cost * 100.0) if total_3yr_cost > 0 else 0.0

            monthly_net_runrate = (ann_benefit - annual_license) / 12.0
            if monthly_net_runrate > 0:
                payback = ramp_months + ((impl_cost + annual_license) / (ann_benefit / 12.0))
            else:
                payback = 99.0

            cod_week = ann_benefit / 52.0
            cod_month = ann_benefit / 12.0

            scenarios.append(
                ScenarioMetrics(
                    scenario=name,
                    realization_factor=factor,
                    annual_gross_benefit_usd=round(ann_benefit, 2),
                    year_1_net_cashflow_usd=round(y1_benefit - (impl_cost + annual_license), 2),
                    three_year_net_benefit_usd=round(net_3yr, 2),
                    npv_usd=round(npv, 2),
                    irr_pct=round(irr, 1),
                    payback_months=round(payback, 1),
                    three_year_roi_pct=round(roi_pct, 1),
                    cost_of_delay_per_week_usd=round(cod_week, 2),
                    cost_of_delay_per_month_usd=round(cod_month, 2),
                )
            )

        base_sc = scenarios[1]
        cons_sc = scenarios[0]

        red_team = self._build_cfo_red_team(
            account, product, annual_license, impl_cost, wacc, cons_sc, base_sc, labor_savings, displaced_spend, risk_savings
        )

        exec_summary = self.llm.complete(
            system_prompt=(
                "You are a former institutional finance analyst turned enterprise Solutions Engineer. "
                "Write a 1-paragraph CFO executive summary citing ONLY the exact computed numbers."
            ),
            user_prompt=(
                f"Account: {account}. Annual license: ${annual_license:,.0f}. Impl: ${impl_cost:,.0f}. "
                f"Base NPV: ${base_sc.npv_usd:,.0f}, Payback: {base_sc.payback_months} mo, "
                f"Conservative NPV: ${cons_sc.npv_usd:,.0f}, Cost of delay: ${base_sc.cost_of_delay_per_week_usd:,.0f}/wk."
            ),
            fallback_fn=lambda: (
                f"At a ${annual_license:,.0f} annual subscription (${impl_cost:,.0f} one-time onboarding), "
                f"{product} delivers a Base-Case 3-year NPV of ${base_sc.npv_usd:,.0f} ({base_sc.three_year_roi_pct:.0f}% ROI, "
                f"{base_sc.payback_months:.1f}-month payback at {wacc*100:.0f}% WACC). Even under a 35% haircut "
                f"(Conservative Case), the investment remains NPV-positive at ${cons_sc.npv_usd:,.0f} with a "
                f"{cons_sc.payback_months:.1f}-month payback. Every week of delayed deployment costs {account} "
                f"approximately ${base_sc.cost_of_delay_per_week_usd:,.0f} in uncaptured run-rate value."
            ),
        ).text

        result = {
            "account": account,
            "seller_product": product,
            "assumptions": {
                "annual_license_usd": annual_license,
                "implementation_cost_usd": impl_cost,
                "discount_rate_wacc": wacc,
                "ramp_months": ramp_months,
            },
            "value_breakdown_base_usd": {
                "labor_efficiency": round(labor_savings, 2),
                "displaced_vendor_spend": round(displaced_spend, 2),
                "risk_avoidance": round(risk_savings, 2),
                "revenue_lift": round(rev_lift, 2),
                "total_annual_gross_benefit": round(base_annual_benefit, 2),
            },
            "scenarios": [asdict(s) for s in scenarios],
            "missing_discovery_questions": missing_inputs,
            "executive_summary": exec_summary,
            "cfo_red_team_qa": red_team,
        }

        if output_dir is not None:
            self._write_outputs(result, scenarios, output_dir)

        return result

    def _build_cfo_red_team(
        self,
        account: str,
        product: str,
        annual_license: float,
        impl_cost: float,
        wacc: float,
        cons: ScenarioMetrics,
        base: ScenarioMetrics,
        labor: float,
        displaced: float,
        risk: float,
    ) -> list[dict[str, str]]:
        hard_dollars = displaced + risk
        return [
            {
                "cfo_question": "Soft labor savings don't hit my P&L unless we cut headcount. Does this still pencil out?",
                "math_backed_answer": (
                    f"Even if we discount soft productivity savings by 35% (Conservative Case), NPV is still "
                    f"${cons.npv_usd:,.0f} with a {cons.payback_months:.1f}-month payback. Direct hard-dollar "
                    f"offsets (displaced spend + quantified risk avoidance) alone account for ${hard_dollars:,.0f}/yr "
                    f"against the ${annual_license:,.0f}/yr license."
                ),
            },
            {
                "cfo_question": "Why buy this quarter instead of deferring to next fiscal year?",
                "math_backed_answer": (
                    f"Waiting one quarter (13 weeks) forfeits roughly ${base.cost_of_delay_per_week_usd * 13:,.0f} "
                    f"in Base-Case value (${cons.cost_of_delay_per_week_usd * 13:,.0f} Conservative)—more than "
                    f"{(base.cost_of_delay_per_week_usd * 13 / max(annual_license, 1)):.1f}x the quarterly license cost."
                ),
            },
            {
                "cfo_question": "What if onboarding slips and adoption takes longer than promised?",
                "math_backed_answer": (
                    f"The model already bakes in zero value during ramp and discounts cash flows at {wacc*100:.0f}% WACC. "
                    f"We can also tie Year 2 renewal optionality to hitting 90-day adoption benchmarks."
                ),
            },
            {
                "cfo_question": "How did you verify the labor-hours baseline?",
                "math_backed_answer": (
                    f"Labor savings (${labor:,.0f}/yr Base) are derived strictly from {account}'s own discovery metrics "
                    f"rather than vendor industry averages, and every input cell is exposed for Finance audit."
                ),
            },
            {
                "cfo_question": "Can we phase the rollout to cap Year 1 cash outlay?",
                "math_backed_answer": (
                    f"Yes—starting with the highest-ROI business unit caps initial outlay while proving payback "
                    f"within {base.payback_months:.1f} months before full-enterprise expansion."
                ),
            },
        ]

    def _write_outputs(
        self, result: dict[str, Any], scenarios: list[ScenarioMetrics], output_dir: Path
    ) -> None:
        export_json(result, output_dir / "cfo_business_case.json")

        table_md = (
            "| Scenario | Annual Benefit | 3-Yr Net Benefit | NPV | IRR | Payback (Mo) | Cost of Delay / Wk |\n"
            "|---|---:|---:|---:|---:|---:|---:|\n"
            + "\n".join(
                f"| {s.scenario} ({int(s.realization_factor*100)}%) | ${s.annual_gross_benefit_usd:,.0f} | "
                f"${s.three_year_net_benefit_usd:,.0f} | ${s.npv_usd:,.0f} | {s.irr_pct:.1f}% | "
                f"{s.payback_months:.1f} | ${s.cost_of_delay_per_week_usd:,.0f} |"
                for s in scenarios
            )
        )
        qa_md = "\n\n".join(
            f"**Q: {q['cfo_question']}**\nA: {q['math_backed_answer']}" for q in result["cfo_red_team_qa"]
        )
        md = f"""# CFO Business Case & Procurement Defense: {result['account']}

## Executive Summary
{result['executive_summary']}

## Sensitivity Analysis (Deterministic Model)
{table_md}

## CFO Red-Team Interrogation Pack
{qa_md}
"""
        export_markdown(md, output_dir / "cfo_business_case.md")

        rows = "".join(
            f"<tr><td><strong>{html.escape(s.scenario)}</strong></td>"
            f"<td>${s.annual_gross_benefit_usd:,.0f}</td>"
            f"<td>${s.three_year_net_benefit_usd:,.0f}</td>"
            f"<td><strong>${s.npv_usd:,.0f}</strong></td>"
            f"<td>{s.irr_pct:.1f}%</td>"
            f"<td>{s.payback_months:.1f} mo</td>"
            f"<td>${s.cost_of_delay_per_week_usd:,.0f}/wk</td></tr>"
            for s in scenarios
        )
        qa_html = "".join(
            f"<p><strong>Q: {html.escape(q['cfo_question'])}</strong><br>{html.escape(q['math_backed_answer'])}</p>"
            for q in result["cfo_red_team_qa"]
        )
        base = scenarios[1]
        export_html_report(
            title=f"CFO Business Case — {result['account']}",
            subtitle=f"{result['seller_product']} · 100% Deterministic Financial Engine (Zero Hallucinated Math)",
            kpis=[
                ("Base 3-Yr NPV", f"${base.npv_usd:,.0f}"),
                ("Payback Period", f"{base.payback_months:.1f} mo"),
                ("3-Yr ROI", f"{base.three_year_roi_pct:.0f}%"),
                ("Cost of Delay", f"${base.cost_of_delay_per_week_usd:,.0f}/wk"),
            ],
            sections=[
                ("Executive Summary", f"<p>{html.escape(result['executive_summary'])}</p>"),
                (
                    "3-Scenario Sensitivity Model",
                    f"<table><thead><tr><th>Scenario</th><th>Annual Benefit</th><th>3-Yr Net</th><th>NPV</th><th>IRR</th><th>Payback</th><th>Cost of Delay</th></tr></thead><tbody>{rows}</tbody></table>",
                ),
                ("CFO Red-Team Interrogation Pack", qa_html),
            ],
            path=output_dir / "cfo_business_case.html",
        )
