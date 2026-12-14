"""Unified CLI for the GTM Agent Suite."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from gtm_agents.agents import (
    DealMathEngineAgent,
    LossAutopsyAgent,
    ShadowChampionAgent,
    SignalArbitrageAgent,
)
from gtm_agents.core.llm import LLMClient

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT_DIR / "sample_data"


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_shadow_champion(input_path: Path, out_dir: Path, provider: str) -> None:
    agent = ShadowChampionAgent(LLMClient(provider=provider))
    res = agent.run(_load_json(input_path), output_dir=out_dir / "shadow_champion")
    print(
        f"[ShadowChampion] {res.account} | Fragility: {res.fragility_score}/100 "
        f"({res.risk_tier}) | Missing Veto Roles: {len(res.missing_shadow_blockers)}"
    )


def run_signal_arbitrage(input_path: Path, out_dir: Path, provider: str) -> None:
    agent = SignalArbitrageAgent(LLMClient(provider=provider))
    res = agent.run(_load_json(input_path), output_dir=out_dir / "signal_arbitrage")
    top = res["ranked_accounts"][0] if res["ranked_accounts"] else {}
    print(
        f"[SignalArbitrage] Scored {res['accounts_evaluated']} accounts | "
        f"Tier-1 Strike Now: {res['tier_1_count']} | Top: {top.get('account')} ({top.get('arbitrage_score')}/100)"
    )


def run_deal_math(input_path: Path, out_dir: Path, provider: str) -> None:
    agent = DealMathEngineAgent(LLMClient(provider=provider))
    res = agent.run(_load_json(input_path), output_dir=out_dir / "deal_math_engine")
    base = res["scenarios"][1]
    print(
        f"[DealMathEngine] {res['account']} | Base NPV: ${base['npv_usd']:,.0f} | "
        f"Payback: {base['payback_months']} mo | Cost of Delay: ${base['cost_of_delay_per_week_usd']:,.0f}/wk"
    )


def run_loss_autopsy(input_path: Path, out_dir: Path, provider: str, as_of: str | None) -> None:
    agent = LossAutopsyAgent(LLMClient(provider=provider))
    res = agent.run(_load_json(input_path), as_of_date=as_of, output_dir=out_dir / "loss_autopsy")
    print(
        f"[LossAutopsy] Audited {res['deals_audited']} deals (${res['total_closed_lost_arr_usd']:,.0f} ARR) | "
        f"Recoverable Now: ${res['recoverable_strike_now_arr_usd']:,.0f} | "
        f"Polite CRM Lies Exposed: {res['polite_crm_lies_exposed']}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gtm-agents",
        description="Run any or all of the 4 GTM AI Agents (ShadowChampion, SignalArbitrage, DealMathEngine, LossAutopsy).",
    )
    parser.add_argument(
        "agent",
        choices=["shadow-champion", "signal-arbitrage", "deal-math", "loss-autopsy", "run-all"],
        help="Which agent to run, or 'run-all' to execute the full suite.",
    )
    parser.add_argument("--input", type=Path, help="Path to custom JSON input file.")
    parser.add_argument("--demo", action="store_true", help="Run with bundled enterprise sample data.")
    parser.add_argument("--output-dir", type=Path, default=Path("sample_outputs"), help="Directory for generated outputs.")
    parser.add_argument("--provider", default="auto", choices=["auto", "anthropic", "openai", "gemini", "offline"])
    parser.add_argument("--as-of", default="2026-12-14", help="Reference date (YYYY-MM-DD) for LossAutopsy renewal windows.")

    args = parser.parse_args(argv)
    out_dir: Path = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.agent == "run-all":
        run_shadow_champion(SAMPLE_DIR / "shadow_champion_deal.json", out_dir, args.provider)
        run_signal_arbitrage(SAMPLE_DIR / "signal_arbitrage_accounts.json", out_dir, args.provider)
        run_deal_math(SAMPLE_DIR / "deal_math_discovery.json", out_dir, args.provider)
        run_loss_autopsy(SAMPLE_DIR / "loss_autopsy_crm.json", out_dir, args.provider, args.as_of)
        print(f"\nAll 4 agents completed. Outputs written to: {out_dir.resolve()}")
        return 0

    default_map = {
        "shadow-champion": SAMPLE_DIR / "shadow_champion_deal.json",
        "signal-arbitrage": SAMPLE_DIR / "signal_arbitrage_accounts.json",
        "deal-math": SAMPLE_DIR / "deal_math_discovery.json",
        "loss-autopsy": SAMPLE_DIR / "loss_autopsy_crm.json",
    }
    input_path = args.input if args.input else default_map[args.agent]

    if args.agent == "shadow-champion":
        run_shadow_champion(input_path, out_dir, args.provider)
    elif args.agent == "signal-arbitrage":
        run_signal_arbitrage(input_path, out_dir, args.provider)
    elif args.agent == "deal-math":
        run_deal_math(input_path, out_dir, args.provider)
    elif args.agent == "loss-autopsy":
        run_loss_autopsy(input_path, out_dir, args.provider, args.as_of)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
