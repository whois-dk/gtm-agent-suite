"""Agent 2: SignalArbitrage — Compound Public-Record Pain & Asymmetric POV Agent.

Filters out noisy, commoditized triggers ("raised Series B") and detects compound,
asymmetric public-record signals across:
- SEC / Form ADV / compliance risk disclosures
- Open job descriptions (mining verbatim manual-workflow pain lines)
- Public tech-stack gaps and vendor churn indicators
- Recent leadership / regulatory pressure events

Outputs ranked account arbitrage scores, verbatim smoking-gun evidence, 3-touch
zero-fluff POV outbound sequences, and Clay/HubSpot-ready CSV + JSON webhooks.
"""

from __future__ import annotations

import html
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from gtm_agents.core.exporters import (
    build_clay_webhook_payload,
    export_csv,
    export_html_report,
    export_json,
    export_markdown,
)
from gtm_agents.core.llm import LLMClient


PAIN_LEXICON: list[tuple[str, str, int]] = [
    (r"manual(?:ly)? (?:reconcil|audit|track|review|remov|scrape|compile|monitor)", "MANUAL_WORKFLOW_BLEED", 24),
    (r"(?:data broker|doxx|executive privacy|pii exposure|personal data|cyber threat|impersonation)", "EXECUTIVE_PRIVACY_EXPOSURE", 26),
    (r"(?:sec examination|form adv|finra|gdpr|ccpa|compliance audit|regulatory scrutiny|material weakness)", "REGULATORY_PRESSURE", 25),
    (r"(?:legacy|fragmented|spreadsheet|excel-based|disparate systems|siloed data)", "LEGACY_TECH_DEBT", 18),
    (r"(?:scale|scaling|rapid growth|new fund|acquisition|portfolio companies)", "EXPANSION_COMPLEXITY", 14),
    (r"(?:ciso|cco|head of security|vp compliance|revops|gtm engineer)", "BUDGET_HOLDER_HIRING", 15),
]

COMMODITY_SIGNALS = {"raised funding", "general hiring", "company anniversary", "press release"}


@dataclass
class AccountArbitragePlan:
    account: str
    domain: str
    vertical: str
    target_persona: str
    arbitrage_score: int
    tier: str
    signal_categories: list[str]
    smoking_gun_quotes: list[str]
    commodity_noise_filtered: list[str]
    email_1_pov: str
    email_2_followup: str
    cold_call_opener: str
    linkedin_dm: str


class SignalArbitrageAgent:
    """Scores compound public-record signals and writes artifact-backed POV outbound."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm or LLMClient()

    def run(self, payload: dict[str, Any], output_dir: Path | None = None) -> dict[str, Any]:
        seller_product = payload.get("seller_product", "Our Platform")
        seller_wedge = payload.get("seller_wedge", "eliminates manual risk and compresses time-to-value")
        accounts = payload.get("accounts", [])

        plans: list[AccountArbitragePlan] = []
        for acct in accounts:
            plans.append(self._analyze_account(acct, seller_product, seller_wedge))

        plans.sort(key=lambda p: p.arbitrage_score, reverse=True)
        clay_payload = build_clay_webhook_payload(
            agent_name="SignalArbitrage",
            records=[asdict(p) for p in plans],
        )

        result = {
            "seller_product": seller_product,
            "accounts_evaluated": len(plans),
            "tier_1_count": sum(1 for p in plans if p.tier == "TIER_1_STRIKE_NOW"),
            "ranked_accounts": [asdict(p) for p in plans],
            "clay_webhook_payload": clay_payload,
        }

        if output_dir is not None:
            self._write_outputs(result, plans, output_dir)

        return result

    def _analyze_account(
        self, acct: dict[str, Any], seller_product: str, seller_wedge: str
    ) -> AccountArbitragePlan:
        artifacts = acct.get("public_artifacts", [])
        raw_signals = acct.get("raw_signals", [])

        categories: list[str] = []
        quotes: list[str] = []
        filtered_noise: list[str] = []
        score = 0

        for sig in raw_signals:
            if sig.lower().strip() in COMMODITY_SIGNALS:
                filtered_noise.append(sig)

        for art in artifacts:
            source = art.get("source", "Public Record")
            text = str(art.get("excerpt", ""))
            matched_here = False
            for pat, cat, weight in PAIN_LEXICON:
                m = re.search(pat, text, flags=re.IGNORECASE)
                if m:
                    matched_here = True
                    if cat not in categories:
                        categories.append(cat)
                        score += weight
            if matched_here:
                # Extract crisp sentence containing the match
                clean = " ".join(text.strip().split())
                quotes.append(f"[{source}] \"{clean[:220]}\"")

        # Compound bonus: 2+ distinct artifact sources corroborating pain = true arbitrage
        unique_sources = {art.get("source", "") for art in artifacts}
        if len(categories) >= 2 and len(unique_sources) >= 2:
            score += 18
        if len(categories) >= 3:
            score += 10

        score = min(100, score)
        if score >= 75:
            tier = "TIER_1_STRIKE_NOW"
        elif score >= 50:
            tier = "TIER_2_WARM_SEQUENCE"
        else:
            tier = "TIER_3_MONITOR"

        lead_quote = quotes[0] if quotes else f"[Public Footprint] {acct['name']} operational expansion"
        second_quote = quotes[1] if len(quotes) > 1 else ""
        persona = acct.get("target_persona", "VP / Managing Partner")

        email_1 = self.llm.complete(
            system_prompt=(
                "Write a 75-word max B2B cold email grounded strictly in the provided public-record quote. "
                "Zero fluff, no 'hope this finds you well', sharp executive peer tone."
            ),
            user_prompt=(
                f"Account: {acct['name']}. Persona: {persona}. Product: {seller_product} ({seller_wedge}). "
                f"Evidence: {lead_quote} {second_quote}"
            ),
            fallback_fn=lambda: self._fallback_email_1(
                acct["name"], persona, seller_product, seller_wedge, lead_quote, second_quote
            ),
        ).text

        email_2 = (
            f"Re: {acct['name']} — quick follow-up. Most {acct.get('vertical', 'enterprise')} teams we speak "
            f"with don't realize how fast this compounds until an audit or executive incident hits. "
            f"Worth a 10-min teardown of what we found on {acct['domain']}?"
        )
        opener = (
            f"Hey [First Name], I know I'm catching you cold—I was reading {lead_quote.split(']')[0].lstrip('[')} "
            f"for {acct['name']} and noticed the manual bottleneck you're hiring/disclosing around. "
            f"Got 27 seconds to tell you why I called?"
        )
        linkedin = (
            f"Saw the recent signal at {acct['name']} ({', '.join(categories[:2]) or 'growth'}). "
            f"Put together a 2-min teardown on how {seller_product} {seller_wedge}—happy to send it over, no pitch."
        )

        return AccountArbitragePlan(
            account=acct["name"],
            domain=acct.get("domain", ""),
            vertical=acct.get("vertical", "B2B"),
            target_persona=persona,
            arbitrage_score=score,
            tier=tier,
            signal_categories=categories,
            smoking_gun_quotes=quotes,
            commodity_noise_filtered=filtered_noise,
            email_1_pov=email_1,
            email_2_followup=email_2,
            cold_call_opener=opener,
            linkedin_dm=linkedin,
        )

    def _fallback_email_1(
        self,
        account: str,
        persona: str,
        product: str,
        wedge: str,
        lead_quote: str,
        second_quote: str,
    ) -> str:
        extra = f"\n\nPaired with {second_quote}, it looks like this is hitting your desk right now." if second_quote else ""
        return (
            f"Subject: {account} — quick observation from public filings\n\n"
            f"[First Name] — noticed something specific while reviewing {account}: {lead_quote}.{extra}\n\n"
            f"Teams in your seat usually try to throw headcount at this before realizing {product} {wedge} "
            f"in under 30 days.\n\n"
            f"Open to seeing the exact 3-point benchmark we pulled for {account}?"
        )

    def _write_outputs(
        self, result: dict[str, Any], plans: list[AccountArbitragePlan], output_dir: Path
    ) -> None:
        export_json(result, output_dir / "signal_arbitrage_results.json")
        export_csv([asdict(p) for p in plans], output_dir / "signal_arbitrage_clay_export.csv")

        md_blocks = [f"# SignalArbitrage Ranked Outbound Queue ({result['seller_product']})\n"]
        for p in plans:
            quotes_md = "\n".join(f"  - {q}" for q in p.smoking_gun_quotes) or "  - None"
            md_blocks.append(
                f"## {p.account} — Score: {p.arbitrage_score}/100 ({p.tier})\n"
                f"- **Persona:** {p.target_persona} | **Vertical:** {p.vertical}\n"
                f"- **Compound Signals:** {', '.join(p.signal_categories)}\n"
                f"- **Noise Filtered Out:** {', '.join(p.commodity_noise_filtered) or 'None'}\n"
                f"- **Smoking-Gun Evidence:**\n{quotes_md}\n\n"
                f"### Email 1 (Artifact-Backed POV)\n```text\n{p.email_1_pov}\n```\n"
                f"### Cold Call Opener\n> {p.cold_call_opener}\n"
            )
        export_markdown("\n".join(md_blocks), output_dir / "signal_arbitrage_report.md")

        rows = "".join(
            f"<tr><td><strong>{html.escape(p.account)}</strong><br><small>{html.escape(p.vertical)}</small></td>"
            f"<td><span class='pill {'pill-good' if p.arbitrage_score >= 75 else 'pill-warn'}'>{p.arbitrage_score}/100</span></td>"
            f"<td>{html.escape(', '.join(p.signal_categories))}</td>"
            f"<td>{html.escape(p.smoking_gun_quotes[0] if p.smoking_gun_quotes else '—')}</td></tr>"
            for p in plans
        )
        top_email = html.escape(plans[0].email_1_pov) if plans else ""
        export_html_report(
            title="SignalArbitrage — Asymmetric Outbound Queue",
            subtitle=f"Product: {result['seller_product']} · Commodity Noise Stripped · Clay/HubSpot Export Ready",
            kpis=[
                ("Accounts Scored", str(result["accounts_evaluated"])),
                ("Tier 1 Strike-Now", str(result["tier_1_count"])),
                ("Top Score", f"{plans[0].arbitrage_score}/100" if plans else "0"),
                ("Top Account", plans[0].account if plans else "N/A"),
            ],
            sections=[
                (
                    "Ranked Compound-Signal Accounts",
                    f"<table><thead><tr><th>Account</th><th>Arbitrage Score</th><th>Compound Signals</th><th>Primary Smoking Gun</th></tr></thead><tbody>{rows}</tbody></table>",
                ),
                (
                    f"Top-Ranked POV Email ({plans[0].account if plans else 'N/A'})",
                    f"<pre>{top_email}</pre>",
                ),
            ],
            path=output_dir / "signal_arbitrage_report.html",
        )
