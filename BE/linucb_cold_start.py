"""US9.3: read-only recommendation orchestration, including empty history.

Input consists of backend-owned dish/history snapshots, never client-supplied
preferences or rewards. No database, event writer, checkpoint IO or training.
"""

from dataclasses import dataclass
from typing import Iterable

from linucb import LinUCBError, ScoredArm
from linucb_features import DishFeatures, FeatureSchema, HistoryProfile
from linucb_service import LinUCBRanker


@dataclass(frozen=True)
class RecommendationBatch:
    """Immutable decisions and honest provenance for the future US9.1 adapter.

    history_profile summarizes observations, not verified tastes. model_revision
    counts mathematical updates; it does not count or certify production events.
    """

    history_profile: HistoryProfile
    model_revision: int
    recommendations: tuple[ScoredArm, ...]

    @property
    def schema_id(self) -> str:
        return self.history_profile.schema_id

    @property
    def user_cold_start(self) -> bool:
        return self.history_profile.observation_count == 0

    @property
    def model_cold_start(self) -> bool:
        return self.model_revision == 0


class LinUCBRecommendationService:
    """One long-lived serving ranker, shared across cold and non-cold requests.

    Inject a trusted, already-loaded serving ranker to retain learned parameters.
    With no ranker, initialize once with the US9.2 defaults (28 dimensions,
    A=lambda*I, b=0, alpha=lambda=1). Never reset it for a new user.
    """

    def __init__(self, ranker: LinUCBRanker | None = None):
        self._ranker = LinUCBRanker() if ranker is None else ranker
        if not isinstance(self._ranker, LinUCBRanker):
            raise LinUCBError("Expected a LinUCBRanker")
        if self._ranker.model.purpose != "serving":
            raise LinUCBError("Recommendation service requires a read-only serving model")
        if (self._ranker.model.dimension != self.schema.dimension
                or self._ranker.model.schema_id != self.schema.fingerprint):
            raise LinUCBError("Ranker model and encoder schema differ")

    @property
    def schema(self) -> FeatureSchema:
        return self._ranker.schema

    def recommend(self, candidates: Iterable[DishFeatures], *,
                  history: Iterable[DishFeatures], top_k: int | None = None) -> RecommendationBatch:
        """Rank using a fresh profile of the supplied observations on each call.

        History is mandatory: an explicit empty iterable means *known empty*.
        None, malformed history and reader exceptions are errors, not cold-start.
        The future API must scope history to its JWT owner and decision cutoff,
        resolve trusted snapshots and deduplicate source events before this call.
        No event-type weights, fabricated observations or reward policy are added.
        """
        if history is None or candidates is None:
            raise LinUCBError("Provide candidates and explicitly loaded history, even when empty")
        profile = self._ranker.encoder.profile(history)
        ranked = self._ranker.rank(candidates, profile=profile, top_k=top_k)
        return RecommendationBatch(profile, self._ranker.model.revision, tuple(ranked))

    def recommend_new_user(self, candidates: Iterable[DishFeatures], *,
                           top_k: int | None = None) -> RecommendationBatch:
        """Use only after the caller has established that this user's history is empty.

        Candidate features still contribute to LinUCB's score. Empty history is
        never replaced with popularity, random picks or made-up user preferences.
        """
        return self.recommend(candidates, history=(), top_k=top_k)
