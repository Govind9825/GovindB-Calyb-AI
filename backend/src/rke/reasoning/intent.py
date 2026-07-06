"""
rke/reasoning/intent.py
=======================
Determines the query intent classification based on keywords and syntax structures.
"""

from enum import Enum
import re


class QueryIntent(str, Enum):
    METHOD_SEARCH = "MethodSearch"       # e.g., "what methods are used for NLP?"
    GAP_FINDING = "GapFinding"           # e.g., "what limitations/gaps exist in Transformers?"
    COMPARISON = "Comparison"             # e.g., "compare BERT and GPT on Accuracy"
    EVALUATION_SEARCH = "EvaluationSearch"# e.g., "what are the scores of BERT on GLUE?"
    GENERAL_EXPLORE = "GeneralExplore"   # default query intent


class IntentClassifier:
    """Classifies queries into ontology intent classes using deterministic heuristics."""

    def __init__(self) -> None:
        # Define keywords mapping to intents
        self.rules = [
            (QueryIntent.GAP_FINDING, re.compile(
                r"\b(gap|gaps|limitation|limitations|drawback|drawbacks|weakness|future work|shortcoming|shortcomings)\b",
                re.IGNORECASE
            )),
            (QueryIntent.COMPARISON, re.compile(
                r"\b(compare|comparison|versus|vs|difference|better than|outperform|outperforms)\b",
                re.IGNORECASE
            )),
            (QueryIntent.EVALUATION_SEARCH, re.compile(
                r"\b(score|scores|accuracy|bleu|f1|metric|metrics|performance|evaluated|results|achieve|achieved)\b",
                re.IGNORECASE
            )),
            (QueryIntent.METHOD_SEARCH, re.compile(
                r"\b(method|methods|technique|techniques|model|models|architecture|architectures|framework)\b",
                re.IGNORECASE
            )),
        ]

    def classify(self, query: str) -> QueryIntent:
        """Classify a user query to target the appropriate graph search strategy."""
        for intent, regex in self.rules:
            if regex.search(query):
                return intent
        return QueryIntent.GENERAL_EXPLORE
