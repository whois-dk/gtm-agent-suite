"""Agent 1: ShadowChampion — Multi-Thread Political & Power-Map Agent.

Reverse-engineers hidden buying-committee politics on active B2B enterprise deals:
1. Maps engaged stakeholders by role, sentiment, and buying authority.
2. Detects missing "shadow veto holders" (CFO, CISO/InfoSec, General Counsel, Procurement)
   based on deal ACV, vertical, and stage.
3. Computes a deterministic Political Fragility Score (0-100) + Slippage Risk Tier.
4. Generates champion-voice internal Slack messages, a 1-page Internal Business Case Memo,
   and ghostwritten multi-threading intros to loop in missing executives before Stage 3 stall.
"""

from __future__ import annotations

import html
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from gtm_agents.core.exporters import (
    build_hubspot_note_payload,
    export_html_report,
    export_json,
    export_markdown,
)
from gtm_agents.core.llm import LLMClient


REQUIRED_COMMITTEE_BY_PROFILE: dict[str, list[dict[str, Any]]] = {
    "enterprise_high_compliance": [
        {
            "role": "Economic Buyer (CFO / Managing Partner / VP Finance)",
            "keywords": ["cfo", "finance", "managing partner", "coo", "chief operating", "budget"],
            "veto_weight": 30,
            "typical_objection": "Unclear payback period vs. current headcount/vendor budget and unbudgeted Q-end spend.",
            "preempt_hook": "12-month hard-dollar payback model + zero incremental headcount required.",
        },
        {
            "role": "Security / Privacy Veto (CISO / Head of InfoSec / IT Director)",
            "keywords": ["ciso", "security", "infosec", "privacy", "it director", "cto", "vp engineering"],
            "veto_weight": 25,
            "typical_objection": "Data residency, zero-data-retention AI guarantees, SOC 2 Type II, and SSO/RBAC.",
            "preempt_hook": "Zero-training data architecture, SOC 2 Type II packet, and 15-minute technical review.",
        },
        {
            "role": "Legal / Compliance Veto (General Counsel / CCO)",
            "keywords": ["general counsel", "legal", "cco", "compliance", "counsel", "risk"],
            "veto_weight": 20,
            "typical_objection": "AI liability clauses, DPA redlines, and regulatory audit trail requirements.",
            "preempt_hook": "Pre-redlined enterprise DPA + immutable audit log export for regulators.",
        },
        {
            "role": "Operational Champion (VP / Director / Head of Function)",
            "keywords": ["vp", "director", "head of", "principal", "partner", "lead"],
            "veto_weight": 15,
            "typical_objection": "Team adoption friction and migration effort during peak quarter.",
            "preempt_hook": "White-glove 14-day pilot with zero disruption to existing workflows.",
        },
        {
            "role": "Procurement / Vendor Management",
            "keywords": ["procurement", "vendor", "purchasing", "sourcing"],
            "veto_weight": 10,
            "typical_objection": "Multi-year lock-in, auto-renewal terms, and payment net terms.",
            "preempt_hook": "Flexible annual opt-out milestone tied to 90-day adoption KPIs.",
        },
    ]
}

STAGE_MULTIPLIERS = {
    "discovery": 0.65,
    "qualification": 0.75,
    "demo": 0.90,
    "technical_eval": 1.05,
    "proposal": 1.20,
    "negotiation": 1.35,
}


@dataclass
class ShadowBlocker:
    role: str
    veto_weight: int
    status: str
    typical_objection: str
    preempt_hook: str


@dataclass
class PoliticalAuditResult:
    deal_name: str
    account: str
    acv_usd: float
    stage: str
    fragility_score: int
    risk_tier: str
    engaged_count: int
    active_champion: str
    missing_shadow_blockers: list[dict[str, Any]]
    transcript_red_flags: list[str]
    champion_slack_forward: str
    internal_memo_md: str
    multithread_intros: list[dict[str, str]]
    hubspot_note_payload: dict[str, Any]
    llm_provider: str


class ShadowChampionAgent:
    """Detects single-threaded deal risk and arms champions to win closed-door reviews."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm or LLMClient()

    def run(self, deal_data: dict[str, Any], output_dir: Path | None = None) -> PoliticalAuditResult:
        deal_name = deal_data["deal_name"]
        account = deal_data["account"]
        acv = float(deal_data.get("acv_usd", 0))
        stage = str(deal_data.get("stage", "demo")).lower()
        stakeholders = deal_data.get("stakeholders", [])
        transcript = str(deal_data.get("latest_transcript", ""))
        product_name = deal_data.get("seller_product", "Our Platform")
        value_prop = deal_data.get("value_prop", "automates manual workflows and cuts operational risk")

        engaged_titles = [
            f"{s.get('title', '')} {s.get('role', '')}".lower()
            for s in stakeholders
            if s.get("engaged", True)
        ]
        committee = REQUIRED_COMMITTEE_BY_PROFILE["enterprise_high_compliance"]
        missing: list[ShadowBlocker] = []
        raw_risk = 0.0

        for req in committee:
            matched = any(
                any(kw in title for kw in req["keywords"]) for title in engaged_titles
            )
            if not matched:
                weight = req["veto_weight"]
                if "Procurement" in req["role"] and acv < 75_000:
                    weight = 4
                raw_risk += weight
                missing.append(
                    ShadowBlocker(
                        role=req["role"],
                        veto_weight=weight,
                        status="UNENGAGED_SHADOW_VETO",
                        typical_objection=req["typical_objection"],
                        preempt_hook=req["preempt_hook"],
                    )
                )

        engaged_list = [s for s in stakeholders if s.get("engaged", True)]
        if len(engaged_list) <= 1:
            raw_risk += 20
        elif len(engaged_list) == 2:
            raw_risk += 8

        red_flags = self._detect_transcript_red_flags(transcript)
        raw_risk += min(len(red_flags) * 6, 18)

        stage_mult = STAGE_MULTIPLIERS.get(stage, 1.0)
        fragility_score = int(min(100, round(raw_risk * stage_mult)))

        if fragility_score >= 70:
            risk_tier = "CRITICAL_SLIPPAGE_RISK"
        elif fragility_score >= 45:
            risk_tier = "MODERATE_POLITICAL_RISK"
        else:
            risk_tier = "WELL_MULTITHREADED"

        champion = self._pick_champion(engaged_list)

        slack_resp = self.llm.complete(
            system_prompt=(
                "You are an elite enterprise sales strategist. Write a concise, natural internal "
                "Slack message in the champion's own voice (zero vendor buzzwords) to socialize "
                "a software initiative with an executive sponsor."
            ),
            user_prompt=(
                f"Account: {account}. ACV: ${acv:,.0f}. Champion: {champion}. "
                f"Missing blockers: {[m.role for m in missing]}. Product: {product_name} ({value_prop}). "
                f"Red flags: {red_flags}."
            ),
            fallback_fn=lambda: self._fallback_slack(
                account, champion, product_name, value_prop, acv, missing
            ),
        )

        memo_resp = self.llm.complete(
            system_prompt=(
                "Write a crisp 1-page internal business case memo written FROM the champion TO "
                "their executive committee. Preempt every missing blocker's objection directly."
            ),
            user_prompt=(
                f"Account: {account}. Champion: {champion}. ACV: ${acv:,.0f}. "
                f"Product: {product_name}. Value: {value_prop}. Missing: {[asdict(m) for m in missing]}."
            ),
            fallback_fn=lambda: self._fallback_internal_memo(
                account, champion, product_name, value_prop, acv, missing, red_flags
            ),
        )

        intros = self._build_multithread_intros(champion, product_name, account, missing)

        summary_md = self._render_markdown(
            deal_name,
            account,
            acv,
            stage,
            fragility_score,
            risk_tier,
            champion,
            missing,
            red_flags,
            slack_resp.text,
            memo_resp.text,
            intros,
        )

        hs_payload = build_hubspot_note_payload(
            deal_id=str(deal_data.get("hubspot_deal_id", "demo-deal-001")),
            title=f"[ShadowChampion] Political Fragility: {fragility_score}/100 ({risk_tier})",
            body_md=summary_md[:3500],
        )

        result = PoliticalAuditResult(
            deal_name=deal_name,
            account=account,
            acv_usd=acv,
            stage=stage,
            fragility_score=fragility_score,
            risk_tier=risk_tier,
            engaged_count=len(engaged_list),
            active_champion=champion,
            missing_shadow_blockers=[asdict(m) for m in missing],
            transcript_red_flags=red_flags,
            champion_slack_forward=slack_resp.text,
            internal_memo_md=memo_resp.text,
            multithread_intros=intros,
            hubspot_note_payload=hs_payload,
            llm_provider=memo_resp.provider,
        )

        if output_dir is not None:
            self._write_outputs(result, summary_md, output_dir)

        return result

    def _detect_transcript_red_flags(self, transcript: str) -> list[str]:
        patterns = [
            (
                r"(?:run this by|share it with|present to|get sign[- ]?off from)[^.]{0,50}(?:boss|cfo|managing partner|partners|board|committee)",
                "Champion lacks unilateral sign-off authority; executive approval gate unmapped.",
            ),
            (
                r"(?:security|infosec|general counsel|legal|it lead)[^.]{0,40}(?:need to|has to|will|must)[^.]{0,25}(?:review|sign off|approve|vet)",
                "Unengaged Security/Legal veto gate explicitly mentioned in transcript.",
            ),
            (
                r"(?:no formal budget|don't have a formal budget|out of cycle|next fiscal|until q[1-4])",
                "Budget timing friction detected — requires CFO Cost-of-Inaction business case.",
            ),
            (
                r"(?:current vendor|happy with|currently using|renewing with)",
                "Incumbent inertia present — political switching cost not yet neutralized.",
            ),
            (
                r"send me[^.]{0,40}(?:deck|slides|pricing)[^.]{0,30}(?:share|forward|pass)",
                "Classic 'deck-forwarding trap' — champion is pitching blind without seller in room.",
            ),
        ]
        found: list[str] = []
        lower = transcript.lower()
        for pat, msg in patterns:
            if re.search(pat, lower):
                found.append(msg)
        return found

    def _pick_champion(self, engaged: list[dict[str, Any]]) -> str:
        if not engaged:
            return "Unidentified Contact"
        ranked = sorted(engaged, key=lambda s: float(s.get("champion_score", 0.5)), reverse=True)
        top = ranked[0]
        return f"{top.get('name', 'Unknown')} ({top.get('title', 'Stakeholder')})"

    def _fallback_slack(
        self,
        account: str,
        champion: str,
        product: str,
        value_prop: str,
        acv: float,
        missing: list[ShadowBlocker],
    ) -> str:
        top_blocker = missing[0].role.split("(")[0].strip() if missing else "Leadership"
        return (
            f"Quick heads-up for {top_blocker}: we've been evaluating {product} to solve "
            f"our workflow bottleneck ({value_prop}). Early numbers show clear ROI against the "
            f"~${acv:,.0f}/yr investment without adding headcount. Before we go further, I'd love "
            f"15 mins with you and their solutions lead next week so you can poke holes in the "
            f"security/ROI math early rather than at contract time. I put a 1-pager together—want me to drop it here?"
        )

    def _fallback_internal_memo(
        self,
        account: str,
        champion: str,
        product: str,
        value_prop: str,
        acv: float,
        missing: list[ShadowBlocker],
        red_flags: list[str],
    ) -> str:
        preempt_lines = "\n".join(
            f"- **{m.role}**: *Expected concern:* {m.typical_objection}  \n  *Mitigation:* {m.preempt_hook}"
            for m in missing
        ) or "- All core buying committee roles are already engaged."
        return f"""# Internal Initiative Brief: {product} Evaluation
**Prepared by:** {champion}  
**Organization:** {account}  
**Estimated Annual Investment:** ${acv:,.0f}

## 1. Why Now (Status Quo Cost)
Our current manual process creates measurable operational drag and executive exposure. {product} {value_prop}, allowing the existing team to absorb growth without incremental headcount.

## 2. Risk & Stakeholder Pre-Emption
To avoid late-stage surprises, we have already mapped the key cross-functional review gates:
{preempt_lines}

## 3. Proposed Next Step (Low-Friction De-Risk)
Approve a 15-minute joint review with Finance and InfoSec this week to validate the ROI assumptions and security architecture before any commercial commitment.
"""

    def _build_multithread_intros(
        self,
        champion: str,
        product: str,
        account: str,
        missing: list[ShadowBlocker],
    ) -> list[dict[str, str]]:
        intros: list[dict[str, str]] = []
        for blocker in missing[:3]:
            role_short = blocker.role.split("(")[0].strip()
            intros.append(
                {
                    "target_role": blocker.role,
                    "subject": f"Quick 15-min sanity check on {product} ({role_short} lens)",
                    "ghostwritten_body": (
                        f"Hi [Name] — looping you in early on {product}, which we're reviewing for {account}. "
                        f"Rather than dropping a contract on your desk later, I asked their team to share their "
                        f"{blocker.preempt_hook.lower()} upfront. Open to a tight 15-min review Thursday or Friday?"
                    ),
                }
            )
        return intros

    def _render_markdown(
        self,
        deal_name: str,
        account: str,
        acv: float,
        stage: str,
        score: int,
        tier: str,
        champion: str,
        missing: list[ShadowBlocker],
        red_flags: list[str],
        slack_msg: str,
        memo_md: str,
        intros: list[dict[str, str]],
    ) -> str:
        blockers_md = "\n".join(
            f"- **{b.role}** (Veto Weight: {b.veto_weight}) — {b.typical_objection}"
            for b in missing
        ) or "- None detected."
        flags_md = "\n".join(f"- {f}" for f in red_flags) or "- No transcript red flags detected."
        intros_md = "\n\n".join(
            f"**To {i['target_role']}**\n- *Subject:* {i['subject']}\n- *Body:* {i['ghostwritten_body']}"
            for i in intros
        )
        return f"""# ShadowChampion Deal Political Audit: {deal_name}

- **Account:** {account}
- **ACV:** ${acv:,.0f} | **Stage:** {stage.upper()}
- **Political Fragility Score:** {score}/100 (**{tier}**)
- **Primary Champion:** {champion}

## Missing Shadow Veto Holders
{blockers_md}

## Transcript Political Red Flags
{flags_md}

## Champion-Forwardable Slack Message
```text
{slack_msg}
```

## Ghostwritten Multi-Threading Intros
{intros_md}

## Internal Executive Memo (Champion Voice)
{memo_md}
"""

    def _write_outputs(self, result: PoliticalAuditResult, md: str, output_dir: Path) -> None:
        export_json(asdict(result), output_dir / "shadow_champion_audit.json")
        export_markdown(md, output_dir / "shadow_champion_audit.md")
        blocker_rows = "".join(
            f"<tr><td>{html.escape(b['role'])}</td><td><span class='pill pill-risk'>{b['veto_weight']}</span></td>"
            f"<td>{html.escape(b['typical_objection'])}</td><td>{html.escape(b['preempt_hook'])}</td></tr>"
            for b in result.missing_shadow_blockers
        )
        flag_items = "".join(f"<li>{html.escape(f)}</li>" for f in result.transcript_red_flags)
        export_html_report(
            title=f"ShadowChampion Audit — {result.account}",
            subtitle=f"{result.deal_name} · Stage: {result.stage.upper()} · Engine: {result.llm_provider}",
            kpis=[
                ("Fragility Score", f"{result.fragility_score}/100"),
                ("Risk Tier", result.risk_tier.replace("_", " ")),
                ("Deal ACV", f"${result.acv_usd:,.0f}"),
                ("Missing Veto Roles", str(len(result.missing_shadow_blockers))),
            ],
            sections=[
                (
                    "Unengaged Shadow Veto Holders",
                    f"<table><thead><tr><th>Role</th><th>Weight</th><th>Likely Objection</th><th>Pre-Emption Wedge</th></tr></thead><tbody>{blocker_rows}</tbody></table>",
                ),
                ("Transcript Red Flags", f"<ul>{flag_items}</ul>"),
                ("Champion-Forwardable Slack Message", f"<pre>{html.escape(result.champion_slack_forward)}</pre>"),
                ("Champion Internal Executive Memo", f"<pre>{html.escape(result.internal_memo_md)}</pre>"),
            ],
            path=output_dir / "shadow_champion_audit.html",
        )
