import re

from nemo.parsers.question_parser import QuestionParser
from nemo.services.relationship_service import RelationshipService


class QuestionRouter:
    def __init__(self, parser=None, relationship_service=None):
        self.parser = parser or QuestionParser()
        self.relationship_service = relationship_service or RelationshipService()

    def route(self, question):
        parsed = self.parser.parse(question)
        wants_explanation = re.search(
            r"\b(why|explain|describe|compare|difference|differences|contrast|story)\b",
            question, re.IGNORECASE,
        )
        if parsed.intent == "relationship" and not wants_explanation:
            mentions = self.relationship_service.resolver.mentions(question)
            # Capitalized-name fallback retains routing for unresolved names.
            if len(mentions) >= 2 or len(parsed.entities) >= 2:
                return "relationship"
        return "general"

    def handle(self, question):
        if self.parser.detect_intent(question) != "relationship":
            return {"type": "general", "result": None}

        mentions = self.relationship_service.resolver.mentions(question)
        if len(mentions) < 2:
            return {
                "type": "relationship", "result": None,
                "message": "I need two entities to find a relationship. Use their note titles or aliases.",
            }
        for name, candidates in mentions:
            if len(candidates) > 1:
                choices = ", ".join(candidates[:6])
                return {
                    "type": "relationship", "result": None,
                    "message": f"Which note do you mean by '{name}'? {choices}. Use a full note path to disambiguate.",
                }
        if len(mentions) > 2:
            return {
                "type": "relationship", "result": None,
                "message": "I found more than two entities. Which two should I connect?",
            }
        source, target = (keys[0] for _, keys in mentions)
        path = self.relationship_service.graph.find_path(source, target)
        return {"type": "relationship", "result": path}
