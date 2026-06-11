from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer

from src.data.loghub import TEMPLATE_SEP


def _split_event_ids(text: str) -> list[str]:
    if not isinstance(text, str) or not text:
        return []
    return text.split()


def _split_templates(text: str) -> list[str]:
    if not isinstance(text, str) or not text:
        return []
    return [item for item in text.split(TEMPLATE_SEP) if item]


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    source_column: str
    vectorizer_factory: Callable[[], CountVectorizer | TfidfVectorizer]


def get_feature_spec(name: str, config: dict) -> FeatureSpec:
    if name == "event_counts":
        return FeatureSpec(
            name=name,
            source_column="event_id_sequence",
            vectorizer_factory=lambda: CountVectorizer(
                tokenizer=_split_event_ids,
                preprocessor=None,
                token_pattern=None,
                lowercase=False,
            ),
        )

    if name == "template_tfidf":
        return FeatureSpec(
            name=name,
            source_column="template_sequence",
            vectorizer_factory=lambda: TfidfVectorizer(
                tokenizer=_split_templates,
                preprocessor=None,
                token_pattern=None,
                lowercase=False,
                min_df=1,
            ),
        )

    if name == "event_ngrams":
        ngram_range = tuple(config.get("event_ngram_range", [1, 3]))
        return FeatureSpec(
            name=name,
            source_column="event_id_sequence",
            vectorizer_factory=lambda: CountVectorizer(
                tokenizer=_split_event_ids,
                preprocessor=None,
                token_pattern=None,
                lowercase=False,
                ngram_range=ngram_range,
            ),
        )

    raise ValueError(f"Unknown feature representation: {name}")

