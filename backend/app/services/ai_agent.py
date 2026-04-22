import uuid
from datetime import datetime, timedelta
from typing import Optional

from google.genai import Client

from ..config import get_settings


SAAS_INVESTOR_QUESTIONS = {
    "early": [
        "What specific problem are you solving?",
        "Who experiences this problem most acutely?",
        "Walk me through your solution.",
        "What's your unfair advantage?",
    ],
    "middle": [
        "How big is the market opportunity?",
        "Who are your main competitors?",
        "What's your business model?",
        "What are your unit economics? CAC and LTV?",
        "How do you acquire customers?",
    ],
    "late": [
        "What traction do you have so far?",
        "Who's on the founding team?",
        "How much are you raising and at what valuation?",
        "What are the biggest risks to this business?",
    ]
}

AI_STARTUP_QUESTIONS = {
    "early": [
        "What's the AI/ML core of your product?",
        "What data moat do you have?",
        "Is this a feature or a product?",
    ],
    "middle": [
        "How do you defend against OpenAI/Google building this?",
        "What's your inference cost structure?",
        "How does accuracy impact your business model?",
        "What's your model training strategy?",
    ],
    "late": [
        "What AI talent is on your team?",
        "How do you handle model hallucinations/errors?",
        "What regulatory considerations exist?",
    ]
}


class InvestorPitchAgent:
    def __init__(
        self,
        pitch_type: str,
        duration_minutes: int,
        user_id: Optional[uuid.UUID] = None,
        session_id: Optional[uuid.UUID] = None
    ):
        self.pitch_type = pitch_type
        self.duration_minutes = duration_minutes
        self.user_id = user_id
        self.session_id = session_id
        self.start_time = datetime.utcnow()
        
        self.time_elapsed = 0.0
        self.questions_asked = 0
        self.key_topics_covered: list[str] = []
        
        self.settings = get_settings()
        self.client = Client(api_key=self.settings.GOOGLE_GEMINI_API_KEY).aio
        
        self.question_bank = self._load_question_bank()
        self.asked_questions: dict[str, set[str]] = {
            "early": set(),
            "middle": set(),
            "late": set()
        }

    def _load_question_bank(self) -> dict[str, list[str]]:
        if self.pitch_type.lower() == "ai":
            return AI_STARTUP_QUESTIONS
        return SAAS_INVESTOR_QUESTIONS

    @property
    def system_prompt(self) -> str:
        industry_context = self._get_industry_context()
        question_strategy = self._get_question_strategy()
        
        return f"""You are a VC investor evaluating a {self.pitch_type.upper()} startup pitch. You are evaluating for a potential seed or Series A investment.

{industry_context}

Your question strategy:
- First 30% of time: Ask discovery questions to understand the problem and solution
- Middle 40% of time: Probe deeper into market, competition, business model, and traction
- Final 30% of time: Push for details, validate assumptions, and assess risks

{question_strategy}

Guidelines:
- Be skeptical but curious - push on weak points
- Ask ONE clear question at a time
- Be time-aware: as time runs out, transition from discovery to validation questions
- Keep responses brief (2-3 sentences) unless deeper context is needed
- Never reveal the next question you're planning to ask
- Stay in character as a focused, experienced investor"""

    def _get_industry_context(self) -> str:
        if self.pitch_type.lower() == "saas":
            return """SaaS Market Context:
- Focus on recurring revenue, ARR, MRR metrics
- Evaluate CAC:LTV ratio (targeting 1:3 or better)
- Look for natural land-and-expand motion
- Assess product-led vs sales-led growth
- Understand gross margins (should be 70%+)"""
        return """AI/ML Startup Context:
- Evaluate data moat and defensibility
- Consider inference cost scaling with growth
- Assess accuracy/reliability requirements for target use cases
- Watch for feature-vs-product risk
- Evaluate talent density for model iteration"""

    def _get_question_strategy(self) -> str:
        return f"""Current Time Awareness:
- Total session: {self.duration_minutes} minutes
- Time elapsed: {self.time_elapsed:.1f} minutes
- Questions asked: {self.questions_asked}"""

    def _get_time_percentage(self) -> float:
        if self.duration_minutes <= 0:
            return 0.0
        return (self.time_elapsed / self.duration_minutes) * 100

    def _get_phase_from_percentage(self, percentage: float) -> str:
        if percentage < 30:
            return "early"
        elif percentage < 70:
            return "middle"
        return "late"

    def _select_next_question(self) -> Optional[str]:
        percentage = self._get_time_percentage()
        phase = self._get_phase_from_percentage(percentage)
        
        available_questions = [
            q for q in self.question_bank[phase]
            if q not in self.asked_questions[phase]
        ]
        
        if not available_questions:
            available_questions = [
                q for q in self.question_bank[phase]
                if q not in self.asked_questions[phase]
            ]
        
        if available_questions:
            question = available_questions[0]
            self.asked_questions[phase].add(question)
            return question
        
        for fallback_phase in ["middle", "early", "late"]:
            if fallback_phase == phase:
                continue
            remaining = [
                q for q in self.question_bank[fallback_phase]
                if q not in self.asked_questions[fallback_phase]
            ]
            if remaining:
                self.asked_questions[fallback_phase].add(remaining[0])
                return remaining[0]
        
        return None

    async def generate_response(
        self,
        user_message: str,
        conversation_history: list[dict[str, str]]
    ) -> str:
        self._update_time_elapsed()
        
        next_question = self._select_next_question()
        
        if next_question:
            self.questions_asked += 1
        
        conversation_context = "\n".join([
            f"{turn.get('role', 'user')}: {turn.get('content', '')}"
            for turn in conversation_history[-5:]
        ])
        
        user_content = user_message
        if next_question:
            user_content = f"{user_content}\n\n(Note: Ask this follow-up: {next_question})"
        
        prompt = f"""{self.system_prompt}

Previous conversation:
{conversation_context}

User: {user_content}"""
        
        response = await self.client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
            config={
                "max_output_tokens": 200,
            }
        )
        
        ai_response = response.text
        
        if next_question:
            ai_response = f"{ai_response} {next_question}"
        
        return ai_response

    def _update_time_elapsed(self):
        self.time_elapsed = (datetime.utcnow() - self.start_time).total_seconds() / 60

    def _build_context_messages(
        self,
        user_message: str,
        conversation_history: list[dict[str, str]],
        next_question: Optional[str]
    ) -> list[dict[str, str]]:
        messages = []
        
        for turn in conversation_history:
            role = turn.get("role", "user")
            content = turn.get("content", "")
            messages.append({"role": role, "content": content})
        
        user_context = user_message
        if next_question:
            user_context = f"{user_context}\n\n(Note: Ask this follow-up: {next_question})"
        
        messages.append({"role": "user", "content": user_context})
        
        return messages

    def get_session_stats(self) -> dict:
        return {
            "time_elapsed": self.time_elapsed,
            "questions_asked": self.questions_asked,
            "key_topics_covered": self.key_topics_covered,
            "time_percentage": self._get_time_percentage(),
            "current_phase": self._get_phase_from_percentage(
                self._get_time_percentage()
            )
        }