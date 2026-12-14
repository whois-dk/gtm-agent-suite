"""Agent 4: LossAutopsy — Closed-Lost Forensic Autopsy & Renewal Resurrection Agent.

Audits a company's Closed-Lost CRM graveyard to recover high-intent pipeline:
1. Detects "Polite CRM Lies" (e.g. CRM says "Timing" or "Price", transcript proves
   missing feature / SOC2 / single-threaded champion).
2. Cross-references true blockers against newly shipped product changelog items.
3. Computes exact Competitor Renewal Cliff proximity (60-120 day strike window).
4. Scores Recoverable ARR and drafts hyper-contextual surgical re-entry emails.
"""

from __future__ import annotations

import html
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from gtm_agents.core.exporters import export_csv, export_html_report, export_json, export_markdown
from gtm_agents.core.llm import LLMClient


ROOT_CAUSE_RULES: list[tuple[str, str, str]] = [
    (r"soc\s*2|hipaa|iso\s*27001|security review|zero[- ]retention|self[- ]host", "MISSING_COMPLIANCE_OR_SECURITY", "soc2_zero_retention"),
    (r"salesforce|hubspot|snowflake|okta|sso|api|webhook|integration", "MISSING_INTEGRATION", "enterprise_integrations"),
    (r"went with|chose|signed with|incumbent|competitor|already locked", "LOST_TO_COMPETITOR", "competitive_displacement"),
    (r"cfo|budget freeze|headcount freeze|procurement|no budget|reorg", "ECONOMIC_OR_POLITICAL_STALL", "cfo_business_case"),
    (r"missing feature|roadmap|custom report|bulk export|multi[- ]entity", "MISSING_PRODUCT_CAPABILITY", "roadmap_feature"),
]

POLITE_CRM_REASONS = {"timing", "no decision", "price", "other", "went dark", "budget"}


@dataclass
class AutopsyRecord:
    deal_name: str
    account: str
    acv_usd: float
    closed_lost_date: str
    crm_stated_reason: str
    forensic_root_cause: str
    polite_lie_detected: bool
    blocker_now_resolved: bool
    matched_changelog_item: str
    competitor: str
    days_until_renewal: int | None
    in_strike_window: bool
    resurrection_score: int
    recommended_action: str
    reentry_email: str


class LossAutopsyAgent:
    """Performs forensic autopsies on Closed-Lost deals to resurrect winnable ARR."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm or LLMClient()

    def run(
        self,
        crm_export: dict[str, Any],
        as_of_date: str | None = None,
        output_dir: Path | None = None,
    ) -> dict[str, Any]:
        today = (
            datetime.strptime(as_of_date, "%Y-%m-%d").date()
            if as_of_date
            else date.today()
        )
        changelog = crm_export.get("shipped_changelog", [])
        deals = crm_export.get("closed_lost_deals", [])

        records: list[AutopsyRecord] = []
        for deal in deals:
            records.append(self._audit_deal(deal, changelog, today))

        records.sort(key=lambda r: (r.resurrection_score, r.acv_usd), reverse=True)

        total_lost_arr = sum(r.acv_usd for r in records)
        strike_now = [r for r in records if r.resurrection_score >= 65]
        recoverable_arr = sum(r.acv_usd for r in strike_now)
        polite_lies = sum(1 for r in records if r.polite_lie_detected)

        result = {
            "as_of_date": today.isoformat(),
            "deals_audited": len(records),
            "total_closed_lost_arr_usd": total_lost_arr,
            "recoverable_strike_now_arr_usd": recoverable_arr,
            "strike_now_deal_count": len(strike_now),
            "polite_crm_lies_exposed": polite_lies,
            "autopsies": [asdict(r) for r in records],
        }

        if output_dir is not None:
            self._write_outputs(result, records, output_dir)

        return result

    def _audit_deal(
        self, deal: dict[str, Any], changelog: list[dict[str, Any]], today: date
    ) -> AutopsyRecord:
        crm_reason = str(deal.get("crm_closed_lost_reason", "Other"))
        notes = f"{deal.get('final_call_notes', '')} {deal.get('last_email', '')}"
        competitor = str(deal.get("competitor_won", "") or "None")
        closed_str = str(deal.get("closed_lost_date", today.isoformat()))
        closed_dt = datetime.strptime(closed_str, "%Y-%m-%d").date()
        term_months = int(deal.get("competitor_term_months", 12))

        # 1. Forensic root-cause classification
        root_cause = "TRUE_NO_PRIORITY"
        capability_tag = ""
        for pat, cause, tag in ROOT_CAUSE_RULES:
            if re.search(pat, notes, flags=re.IGNORECASE):
                root_cause = cause
                capability_tag = tag
                break

        polite_lie = (
            crm_reason.lower().strip() in POLITE_CRM_REASONS
            and root_cause not in {"TRUE_NO_PRIORITY", "ECONOMIC_OR_POLITICAL_STALL"}
        )

        # 2. Match against shipped product changelog
        matched_ship = ""
        for item in changelog:
            tags = [t.lower() for t in item.get("tags", [])]
            keywords = [k.lower() for k in item.get("keywords", [])]
            if (capability_tag and capability_tag in tags) or any(
                kw in notes.lower() for kw in keywords
            ):
                matched_ship = f"{item['title']} (Shipped {item['shipped_date']})"
                break
        blocker_resolved = bool(matched_ship)

        # 3. Competitor renewal cliff calculation (strike window: 30-120 days pre-renewal)
        days_until_renewal: int | None = None
        in_strike_window = False
        if competitor.lower() not in {"none", "", "status quo"}:
            renewal_year = closed_dt.year + (term_months // 12)
            try:
                renewal_dt = closed_dt.replace(year=renewal_year)
            except ValueError:
                renewal_dt = closed_dt.replace(year=renewal_year, day=28)
            while renewal_dt < today:
                renewal_dt = renewal_dt.replace(year=renewal_dt.year + 1)
            days_until_renewal = (renewal_dt - today).days
            in_strike_window = 30 <= days_until_renewal <= 120

        # 4. Deterministic Resurrection Priority Score (0-100)
        score = 20
        if blocker_resolved:
            score += 35
        if in_strike_window:
            score += 30
        elif days_until_renewal is not None and days_until_renewal <= 150:
            score += 12
        if deal.get("recent_trigger"):
            score += 15
        if polite_lie:
            score += 5
        score = min(100, score)

        if score >= 70:
            action = "STRIKE_NOW_MULTI_CHANNEL"
        elif score >= 50:
            action = "WARM_REENGAGE_WITH_CHANGELOG"
        else:
            action = "NURTURE_UNTIL_RENEWAL_WINDOW"

        reentry_email = self.llm.complete(
            system_prompt=(
                "Write a sharp, 70-word Closed-Lost re-entry email referencing the exact prior blocker, "
                "what changed, and the competitor renewal window if applicable. No generic 'checking in'."
            ),
            user_prompt=(
                f"Account: {deal['account']}. Prior blocker: {root_cause}. Resolved: {matched_ship}. "
                f"Competitor: {competitor} ({days_until_renewal} days to renewal). Trigger: {deal.get('recent_trigger', '')}."
            ),
            fallback_fn=lambda: self._fallback_reentry(
                deal, root_cause, matched_ship, competitor, days_until_renewal
            ),
        ).text

        return AutopsyRecord(
            deal_name=deal["deal_name"],
            account=deal["account"],
            acv_usd=float(deal.get("acv_usd", 0)),
            closed_lost_date=closed_str,
            crm_stated_reason=crm_reason,
            forensic_root_cause=root_cause,
            polite_lie_detected=polite_lie,
            blocker_now_resolved=blocker_resolved,
            matched_changelog_item=matched_ship or "None",
            competitor=competitor,
            days_until_renewal=days_until_renewal,
            in_strike_window=in_strike_window,
            resurrection_score=score,
            recommended_action=action,
            reentry_email=reentry_email,
        )

    def _fallback_reentry(
        self,
        deal: dict[str, Any],
        root_cause: str,
        matched_ship: str,
        competitor: str,
        days_until_renewal: int | None,
    ) -> str:
        champion = deal.get("champion_name", "there").split()[0]
        parts = [f"Subject: Quick update since {deal['closed_lost_date'][:7]} ({deal['account']})\n"]
        parts.append(f"{champion} — zero fluff here.")
        if matched_ship:
            parts.append(
                f"When we paused last year, the real hold-up wasn't timing—it was {root_cause.replace('_', ' ').lower()}. "
                f"We just shipped {matched_ship} specifically to close that gap."
            )
        if competitor.lower() not in {"none", "", "status quo"} and days_until_renewal is not None:
            parts.append(
                f"If your {competitor} renewal is coming up in ~{days_until_renewal} days, now is the window "
                f"before auto-renewal locks in to benchmark what we can do at half the overhead."
            )
        if deal.get("recent_trigger"):
            parts.append(f"Also saw {deal['recent_trigger']}—figured this is back on the radar.")
        parts.append("Worth a 12-min side-by-side next week?")
        return "\n\n".join(parts)

    def _write_outputs(
        self, result: dict[str, Any], records: list[AutopsyRecord], output_dir: Path
    ) -> None:
        export_json(result, output_dir / "loss_autopsy_report.json")
        export_csv([asdict(r) for r in records], output_dir / "loss_autopsy_resurrection_queue.csv")

        lines = [
            "# LossAutopsy — Pipeline Resurrection Report",
            f"- **As-Of Date:** {result['as_of_date']}",
            f"- **Closed-Lost ARR Audited:** ${result['total_closed_lost_arr_usd']:,.0f}",
            f"- **Recoverable Strike-Now ARR:** ${result['recoverable_strike_now_arr_usd']:,.0f} ({result['strike_now_deal_count']} deals)",
            f"- **Polite CRM Lies Exposed:** {result['polite_crm_lies_exposed']}\n",
        ]
        for r in records:
            lines.append(
                f"## {r.account} (${r.acv_usd:,.0f}) — Score: {r.resurrection_score}/100 ({r.recommended_action})\n"
                f"- **CRM Reason:** {r.crm_stated_reason} → **Forensic Cause:** {r.forensic_root_cause} "
                f"({'POLITE LIE EXPOSED' if r.polite_lie_detected else 'Aligned'})\n"
                f"- **Shipped Fix:** {r.matched_changelog_item}\n"
                f"- **Competitor Renewal:** {r.competitor} ({r.days_until_renewal} days left)\n\n"
                f"```text\n{r.reentry_email}\n```\n"
            )
        export_markdown("\n".join(lines), output_dir / "loss_autopsy_report.md")

        rows = "".join(
            f"<tr><td><strong>{html.escape(r.account)}</strong><br><small>${r.acv_usd:,.0f} ARR</small></td>"
            f"<td><span class='pill {'pill-good' if r.resurrection_score >= 70 else 'pill-warn'}'>{r.resurrection_score}/100</span></td>"
            f"<td>{html.escape(r.crm_stated_reason)} &rarr; <strong>{html.escape(r.forensic_root_cause)}</strong></td>"
            f"<td>{html.escape(r.matched_changelog_item)}</td>"
            f"<td>{html.escape(r.competitor)} ({r.days_until_renewal if r.days_until_renewal is not None else 'N/A'}d)</td></tr>"
            for r in records
        )
        top_email = html.escape(records[0].reentry_email) if records else ""
        export_html_report(
            title="LossAutopsy — Closed-Lost Pipeline Resurrection",
            subtitle=f"As of {result['as_of_date']} · Forensic CRM Audit & Renewal-Cliff Engine",
            kpis=[
                ("Audited Closed-Lost", f"${result['total_closed_lost_arr_usd']:,.0f}"),
                ("Recoverable Now", f"${result['recoverable_strike_now_arr_usd']:,.0f}"),
                ("Strike-Now Deals", str(result["strike_now_deal_count"])),
                ("CRM Lies Exposed", str(result["polite_crm_lies_exposed"])),
            ],
            sections=[
                (
                    "Resurrection Priority Queue",
                    f"<table><thead><tr><th>Account</th><th>Score</th><th>CRM vs. Forensic Cause</th><th>Shipped Fix</th><th>Renewal Cliff</th></tr></thead><tbody>{rows}</tbody></table>",
                ),
                (
                    f"Top Re-Entry Wedge ({records[0].account if records else 'N/A'})",
                    f"<pre>{top_email}</pre>",
                ),
            ],
            path=output_dir / "loss_autopsy_report.html",
        )
