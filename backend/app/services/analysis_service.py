import uuid
import re
import json
from datetime import datetime
from typing import Optional

from google.genai import Client
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models.pitch_session import PitchSession
from ..models.conversation_turn import ConversationTurn
from ..models.pitch_feedback import PitchFeedback
from ..config import get_settings


class PitchAnalyzer:
    def __init__(self):
        self.settings = get_settings()
        self.client = Client(api_key=self.settings.GOOGLE_GEMINI_API_KEY).aio

    async def analyze_session(self, session_id: uuid.UUID, db: AsyncSession) -> PitchFeedback:
        session = await self._load_session(session_id, db)
        
        transcript = self._build_transcript(session.turns)
        questions_asked = self._extract_questions_asked(session.turns)
        
        communication_metrics = await self._analyze_communication(transcript)
        viability_metrics = await self._analyze_business_viability(transcript, questions_asked)
        conviction_metrics = await self._analyze_conviction(transcript, questions_asked)
        
        communication_score = self._calculate_communication_score(communication_metrics)
        viability_score = self._calculate_viability_score(viability_metrics)
        conviction_score = self._calculate_conviction_score(conviction_metrics)
        
        overall_score = (communication_score + viability_score + conviction_score) / 3
        
        narrative_feedback = await self._generate_narrative_feedback(
            communication_metrics,
            viability_metrics,
            conviction_metrics,
            transcript
        )
        
        feedback = PitchFeedback(
            session_id=session_id,
            communication_score=int(communication_score * 100),
            viability_score=int(viability_score * 100),
            conviction_score=int(conviction_score * 100),
            overall_score=int(overall_score * 100),
            executive_summary=narrative_feedback.get("executive_summary"),
            strengths=narrative_feedback.get("strengths"),
            weaknesses=narrative_feedback.get("weaknesses"),
            actionable_suggestions=narrative_feedback.get("actionable_suggestions"),
            filler_words_count=communication_metrics.get("filler_words_count"),
            avg_pace_wpm=communication_metrics.get("avg_pace_wpm"),
            pause_patterns=communication_metrics.get("pause_patterns"),
            key_points_covered=viability_metrics.get("key_points_covered"),
            questions_answered_well=viability_metrics.get("questions_answered_well"),
            questions_dodged=viability_metrics.get("questions_dodged"),
            analyzed_at=datetime.utcnow()
        )
        
        db.add(feedback)
        await db.commit()
        await db.refresh(feedback)
        
        return feedback

    async def _load_session(self, session_id: uuid.UUID, db: AsyncSession) -> PitchSession:
        result = await db.execute(
            select(PitchSession)
            .options(selectinload(PitchSession.turns))
            .where(PitchSession.id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            raise ValueError(f"Session {session_id} not found")
        return session

    def _build_transcript(self, turns: list[ConversationTurn]) -> str:
        transcript_parts = []
        for turn in sorted(turns, key=lambda t: t.turn_number):
            speaker = "Investor" if turn.speaker == "ai" else "Founder"
            text = turn.text_content or ""
            if text:
                transcript_parts.append(f"{speaker}: {text}")
        return "\n\n".join(transcript_parts)

    def _extract_questions_asked(self, turns: list[ConversationTurn]) -> list[str]:
        questions = []
        for turn in turns:
            if turn.speaker == "ai" and turn.text_content:
                question_pattern = r"[^.?!]*\?"
                matches = re.findall(question_pattern, turn.text_content)
                questions.extend([m.strip() for m in matches if m.strip()])
        return questions

    async def _analyze_communication(self, transcript: str) -> dict:
        filler_pattern = r"\b(um|uh|like|you know|basically|actually|literally|so|I mean)\b"
        filler_matches = re.findall(filler_pattern, transcript.lower())
        filler_words_count = len(filler_matches)
        
        user_turns = [t for t in transcript.split("\n\n") if t.startswith("Founder:")]
        total_words = sum(len(t.split()) for t in user_turns)
        total_duration_estimate = max(len(user_turns) * 2, 1)
        avg_pace_wpm = int(total_words / total_duration_estimate * 60) if total_duration_estimate > 0 else 0
        
        pause_indicators = re.findall(r"\b(pause|silence|let me think|hmm)\b", transcript.lower())
        pause_patterns = {
            "pause_count": len(pause_indicators),
            "estimated_pauses": min(len(pause_indicators), 10)
        }
        
        clarity_assessment = await self._assess_clarity_via_llm(transcript)
        
        return {
            "filler_words_count": filler_words_count,
            "avg_pace_wpm": avg_pace_wpm,
            "pause_patterns": pause_patterns,
            "clarity_score": clarity_assessment.get("clarity_score", 0.5),
            "clarity_details": clarity_assessment.get("details", "")
        }

    async def _assess_clarity_via_llm(self, transcript: str) -> dict:
        user_turns = [t for t in transcript.split("\n\n") if t.startswith("Founder:")]
        combined_text = " ".join(user_turns[:5])
        
        if len(combined_text) < 50:
            return {"clarity_score": 0.5, "details": "Insufficient text for clarity assessment"}
        
        prompt = f"""Analyze this pitch transcript for clarity and articulation. Rate from 0-100 and provide brief notes:

Transcript excerpt:
{combined_text[:1500]}

Respond in JSON format:
{{"clarity_score": <number>, "details": "<brief notes>"}}"""
        
        try:
            response = await self.client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
                config={
                    "max_output_tokens": 200,
                }
            )
            result_text = response.text
            
            score_match = re.search(r'"clarity_score"\s*:\s*(\d+)', result_text)
            details_match = re.search(r'"details"\s*:\s*"([^"]*)"', result_text)
            
            score = int(score_match.group(1)) / 100 if score_match else 0.5
            details = details_match.group(1) if details_match else ""
            
            return {"clarity_score": score, "details": details}
        except Exception:
            return {"clarity_score": 0.5, "details": "LLM assessment unavailable"}

    async def _analyze_business_viability(
        self,
        transcript: str,
        questions_asked: list[str]
    ) -> dict:
        key_components = {
            "problem": ["problem", "pain", "challenge", "struggle"],
            "solution": ["solution", "product", "platform", "service", "we built", "we created"],
            "market": ["market", "tam", "sam", "som", "industry", "opportunity"],
            "traction": ["traction", "revenue", "customers", "growth", "users", " ARR", "MRR"],
            "team": ["team", "founder", "ceo", "cto", "co-founder", "experience", "background"]
        }
        
        user_turns = "\n".join([t for t in transcript.split("\n\n") if t.startswith("Founder:")])
        
        key_points_covered = []
        for component, keywords in key_components.items():
            if any(kw in user_turns.lower() for kw in keywords):
                key_points_covered.append(component)
        
        critical_questions = [
            "problem", "solution", "market", "traction", "competitors",
            "cac", "ltv", "business model", "unfair advantage"
        ]
        
        answered_well = []
        dodged = []
        
        for question in questions_asked:
            question_lower = question.lower()
            response_found = False
            
            for component in key_components:
                if component in question_lower:
                    if component in key_points_covered:
                        answered_well.append(question)
                    else:
                        dodged.append(question)
                    response_found = True
                    break
            
            if not response_found and any(crit in question_lower for crit in critical_questions):
                answered_well.append(question)
        
        market_understanding = await self._assess_market_understanding(user_turns)
        competitive_awareness = await self._assess_competitive_awareness(user_turns)
        financial_literacy = await self._assess_financial_literacy(user_turns)
        
        return {
            "key_points_covered": key_points_covered,
            "questions_answered_well": answered_well[:10],
            "questions_dodged": dodged[:5],
            "market_understanding": market_understanding,
            "competitive_awareness": competitive_awareness,
            "financial_literacy": financial_literacy
        }

    async def _assess_market_understanding(self, text: str) -> float:
        market_indicators = ["tam", "sam", "som", "market size", "billion", "million", "industry"]
        score = sum(1 for ind in market_indicators if ind in text.lower())
        return min(score / 4.0, 1.0)

    async def _assess_competitive_awareness(self, text: str) -> float:
        competition_indicators = ["competitor", "competition", "alternative", "different", "unlike", "advantage"]
        score = sum(1 for ind in competition_indicators if ind in text.lower())
        return min(score / 3.0, 1.0)

    async def _assess_financial_literacy(self, text: str) -> float:
        financial_terms = ["cac", "ltv", "burn", "revenue", "margin", "ARR", "MRR", "unit economics"]
        score = sum(1 for term in financial_terms if term.lower() in text.lower())
        return min(score / 4.0, 1.0)

    async def _analyze_conviction(
        self,
        transcript: str,
        questions_asked: list[str]
    ) -> dict:
        confidence_markers = [
            "we know", "we believe", "certain", "definitely", "absolutely",
            "confident", "proven", "validated", "data shows", "we've seen"
        ]
        
        hedging_markers = [
            "maybe", "perhaps", "might", "could be", "possibly", "I think",
            "not sure", "don't know", "we hope", "we plan to", "we want to"
        ]
        
        user_turns_text = "\n".join([t for t in transcript.split("\n\n") if t.startswith("Founder:")])
        
        confidence_count = sum(1 for m in confidence_markers if m in user_turns_text.lower())
        hedging_count = sum(1 for m in hedging_markers if m in user_turns_text.lower())
        
        confidence_ratio = confidence_count / max(confidence_count + hedging_count, 1)
        
        directness_score = await self._assess_directness(user_turns_text)
        defense_ability = await self._assess_defense_ability(transcript, questions_asked)
        
        objection_handling = await self._assess_objection_handling(user_turns_text)
        
        return {
            "confidence_ratio": confidence_ratio,
            "directness_score": directness_score,
            "defense_ability": defense_ability,
            "objection_handling": objection_handling,
            "confidence_count": confidence_count,
            "hedging_count": hedging_count
        }

    async def _assess_directness(self, text: str) -> float:
        direct_phrases = ["we", "our", "yes", "no", "definitely", "certainly"]
        vague_phrases = ["sort of", "kind of", "maybe", "I guess", "probably"]
        
        direct_count = sum(1 for p in direct_phrases if p in text.lower())
        vague_count = sum(1 for p in vague_phrases if p in text.lower())
        
        score = direct_count / max(direct_count + vague_count * 2, 1)
        return min(score, 1.0)

    async def _assess_defense_ability(self, transcript: str, questions_asked: list[str]) -> float:
        challenge_questions = [q for q in questions_asked if any(
            word in q.lower() for word in ["risk", "problem", "competitor", "why", "weakness", "fail"]
        )]
        
        if not challenge_questions:
            return 0.7
        
        defense_indicators = [
            "because", "here's why", "the reason", "actually", "let me explain",
            "data shows", "we've found", "our customers", "proven"
        ]
        
        user_turns = [t for t in transcript.split("\n\n") if t.startswith("Founder:")]
        defense_count = sum(
            sum(1 for ind in defense_indicators if ind in turn.lower())
            for turn in user_turns
        )
        
        return min(defense_count / len(challenge_questions), 1.0)

    async def _assess_objection_handling(self, text: str) -> float:
        objection_indicators = [
            "however", "although", "that's a good point", "we addressed",
            "we considered", "risk", "challenge", "mitigate"
        ]
        
        score = sum(1 for ind in objection_indicators if ind in text.lower())
        return min(score / 3.0, 1.0)

    def _calculate_communication_score(self, metrics: dict) -> float:
        filler_penalty = min(metrics.get("filler_words_count", 0) / 30, 1.0)
        
        pace = metrics.get("avg_pace_wpm", 0)
        if 120 <= pace <= 180:
            pace_score = 1.0
        elif 100 <= pace <= 200:
            pace_score = 0.7
        else:
            pace_score = 0.4
        
        clarity = metrics.get("clarity_score", 0.5)
        
        pause_score = 1.0 - min(metrics.get("pause_patterns", {}).get("pause_count", 0) / 10, 1.0)
        
        score = (
            (1.0 - filler_penalty) * 0.25 +
            pace_score * 0.25 +
            clarity * 0.35 +
            pause_score * 0.15
        )
        
        return max(0.0, min(score, 1.0))

    def _calculate_viability_score(self, metrics: dict) -> float:
        key_points_weight = 0.35
        key_points_score = len(metrics.get("key_points_covered", [])) / 5.0
        
        questions_weight = 0.25
        answered = len(metrics.get("questions_answered_well", []))
        dodged = len(metrics.get("questions_dodged", []))
        questions_score = answered / max(answered + dodged, 1)
        
        market_weight = 0.15
        market_score = metrics.get("market_understanding", 0.0)
        
        competitive_weight = 0.15
        competitive_score = metrics.get("competitive_awareness", 0.0)
        
        financial_weight = 0.10
        financial_score = metrics.get("financial_literacy", 0.0)
        
        score = (
            key_points_score * key_points_weight +
            questions_score * questions_weight +
            market_score * market_weight +
            competitive_score * competitive_weight +
            financial_score * financial_weight
        )
        
        return max(0.0, min(score, 1.0))

    def _calculate_conviction_score(self, metrics: dict) -> float:
        confidence_weight = 0.30
        confidence_score = metrics.get("confidence_ratio", 0.5)
        
        directness_weight = 0.25
        directness_score = metrics.get("directness_score", 0.5)
        
        defense_weight = 0.25
        defense_score = metrics.get("defense_ability", 0.5)
        
        objection_weight = 0.20
        objection_score = metrics.get("objection_handling", 0.5)
        
        score = (
            confidence_score * confidence_weight +
            directness_score * directness_weight +
            defense_score * defense_weight +
            objection_score * objection_weight
        )
        
        return max(0.0, min(score, 1.0))

    async def _generate_narrative_feedback(
        self,
        communication_metrics: dict,
        viability_metrics: dict,
        conviction_metrics: dict,
        transcript: str
    ) -> dict:
        user_turns = "\n".join([t for t in transcript.split("\n\n") if t.startswith("Founder:")])
        
        prompt = f"""You are an expert startup pitch coach. Analyze this pitch and provide structured feedback in JSON format.

Pitch Transcript (Founder portions):
{user_turns[:2000]}

Communication Metrics:
- Filler words: {communication_metrics.get('filler_words_count', 0)}
- Speaking pace: {communication_metrics.get('avg_pace_wpm', 0)} WPM
- Clarity: {communication_metrics.get('clarity_score', 0) * 100:.0f}%

Viability Metrics:
- Key components covered: {', '.join(viability_metrics.get('key_points_covered', []))}
- Questions answered well: {len(viability_metrics.get('questions_answered_well', []))}
- Market understanding: {viability_metrics.get('market_understanding', 0) * 100:.0f}%
- Competitive awareness: {viability_metrics.get('competitive_awareness', 0) * 100:.0f}%

Conviction Metrics:
- Confidence ratio: {conviction_metrics.get('confidence_ratio', 0) * 100:.0f}%
- Directness: {conviction_metrics.get('directness_score', 0) * 100:.0f}%
- Defense ability: {conviction_metrics.get('defense_ability', 0) * 100:.0f}%

Respond with this JSON structure:
{{
  "executive_summary": {{
    "summary": "<2-3 sentence overall assessment>",
    "overall_impression": "<positive/negative/mixed>"
  }},
  "strengths": [
    {{"title": "<strength name>", "example": "<specific example from transcript>"}}
  ],
  "weaknesses": [
    {{"title": "<weakness name>", "example": "<specific example from transcript>"}}
  ],
  "actionable_suggestions": [
    "<specific actionable suggestion>",
    "<specific actionable suggestion>",
    "<specific actionable suggestion>",
    "<specific actionable suggestion>",
    "<specific actionable suggestion>"
  ]
}}"""
        
        try:
            response = await self.client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
                config={
                    "max_output_tokens": 1500,
                }
            )
            
            result_text = response.text
            
            json_match = re.search(r'\{[\s\S]*\}', result_text)
            if json_match:
                feedback = json.loads(json_match.group())
                return {
                    "executive_summary": feedback.get("executive_summary", {}),
                    "strengths": feedback.get("strengths", [])[:3],
                    "weaknesses": feedback.get("weaknesses", [])[:3],
                    "actionable_suggestions": feedback.get("actionable_suggestions", [])[:5]
                }
        except Exception as e:
            pass
        
        return {
            "executive_summary": {
                "summary": "Pitch analysis completed. Review scores for detailed feedback.",
                "overall_impression": "mixed"
            },
            "strengths": [
                {"title": "Communication", "example": "Clear delivery observed"}
            ],
            "weaknesses": [
                {"title": "Content depth", "example": "Consider adding more specific metrics"}
            ],
            "actionable_suggestions": [
                "Practice answering common investor questions",
                "Include specific metrics and data points",
                "Work on reducing filler words",
                "Clarify your competitive advantage",
                "Prepare for follow-up questions"
            ]
        }
