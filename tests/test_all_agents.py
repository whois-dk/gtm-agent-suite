"""End-to-end automated test suite for all 4 GTM agents, math engines, and webhooks."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from gtm_agents.agents import (
    DealMathEngineAgent,
    LossAutopsyAgent,
    ShadowChampionAgent,
    SignalArbitrageAgent,
)
from gtm_agents.agents.deal_math_engine import compute_irr, compute_npv
from gtm_agents.cli import main as cli_main
from gtm_agents.core.llm import LLMClient
from gtm_agents.core.webhooks import push_clay_webhook, push_hubspot_note

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


class TestGTMAgentSuite(unittest.TestCase):
    def setUp(self) -> None:
        self.llm = LLMClient(provider="offline")

    def test_shadow_champion_detects_missing_veto_holders_and_red_flags(self) -> None:
        data = json.loads((SAMPLE_DIR / "shadow_champion_deal.json").read_text())
        agent = ShadowChampionAgent(self.llm)
        with tempfile.TemporaryDirectory() as tmp:
            res = agent.run(data, output_dir=Path(tmp))
            self.assertGreaterEqual(res.fragility_score, 70)
            self.assertEqual(res.risk_tier, "CRITICAL_SLIPPAGE_RISK")
            self.assertGreaterEqual(len(res.missing_shadow_blockers), 3)
            self.assertGreaterEqual(len(res.transcript_red_flags), 2)
            self.assertTrue((Path(tmp) / "shadow_champion_audit.html").exists())
            self.assertTrue((Path(tmp) / "shadow_champion_audit.json").exists())

    def test_signal_arbitrage_ranks_compound_pain_above_commodity_noise(self) -> None:
        data = json.loads((SAMPLE_DIR / "signal_arbitrage_accounts.json").read_text())
        agent = SignalArbitrageAgent(self.llm)
        with tempfile.TemporaryDirectory() as tmp:
            res = agent.run(data, output_dir=Path(tmp))
            ranked = res["ranked_accounts"]
            self.assertEqual(len(ranked), 4)
            self.assertEqual(ranked[0]["account"], "Northstar Credit Partners")
            self.assertGreaterEqual(ranked[0]["arbitrage_score"], 75)
            self.assertEqual(ranked[-1]["account"], "Harborline Logistics")
            self.assertLess(ranked[-1]["arbitrage_score"], 30)
            self.assertTrue((Path(tmp) / "signal_arbitrage_clay_export.csv").exists())

    def test_deal_math_engine_deterministic_npv_irr_and_scenarios(self) -> None:
        npv = compute_npv(0.10, [-100, 60, 60, 60])
        self.assertAlmostEqual(npv, 49.2111, places=3)
        irr = compute_irr([-100, 60, 60, 60])
        self.assertAlmostEqual(irr, 0.3631, places=3)

        data = json.loads((SAMPLE_DIR / "deal_math_discovery.json").read_text())
        agent = DealMathEngineAgent(self.llm)
        with tempfile.TemporaryDirectory() as tmp:
            res = agent.run(data, output_dir=Path(tmp))
            cons, base, upside = res["scenarios"]
            self.assertLess(cons["npv_usd"], base["npv_usd"])
            self.assertLess(base["npv_usd"], upside["npv_usd"])
            self.assertGreater(cons["npv_usd"], 0)
            self.assertEqual(len(res["cfo_red_team_qa"]), 5)
            self.assertTrue((Path(tmp) / "cfo_business_case.html").exists())

    def test_loss_autopsy_exposes_polite_lies_and_renewal_cliff(self) -> None:
        data = json.loads((SAMPLE_DIR / "loss_autopsy_crm.json").read_text())
        agent = LossAutopsyAgent(self.llm)
        with tempfile.TemporaryDirectory() as tmp:
            res = agent.run(data, as_of_date="2026-12-14", output_dir=Path(tmp))
            self.assertGreaterEqual(res["polite_crm_lies_exposed"], 2)
            self.assertGreater(res["recoverable_strike_now_arr_usd"], 200_000)
            top = res["autopsies"][0]
            self.assertTrue(top["blocker_now_resolved"])
            self.assertTrue(top["in_strike_window"])
            self.assertTrue((Path(tmp) / "loss_autopsy_resurrection_queue.csv").exists())

    def test_webhook_dry_run_validation(self) -> None:
        hs_res = push_hubspot_note({"properties": {"hs_note_body": "test"}}, dry_run=True)
        self.assertFalse(hs_res.sent)
        self.assertIn("dry-run", hs_res.message)

        clay_res = push_clay_webhook({"record_count": 2, "records": [{}, {}]}, dry_run=True)
        self.assertFalse(clay_res.sent)
        self.assertIn("2 records", clay_res.message)

    def test_cli_run_all_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = cli_main(
                ["run-all", "--demo", "--provider", "offline", "--push-hubspot", "--push-clay", "--output-dir", tmp]
            )
            self.assertEqual(rc, 0)
            self.assertTrue((Path(tmp) / "shadow_champion" / "shadow_champion_audit.html").exists())
            self.assertTrue((Path(tmp) / "signal_arbitrage" / "signal_arbitrage_report.html").exists())
            self.assertTrue((Path(tmp) / "deal_math_engine" / "cfo_business_case.html").exists())
            self.assertTrue((Path(tmp) / "loss_autopsy" / "loss_autopsy_report.html").exists())


if __name__ == "__main__":
    unittest.main()
