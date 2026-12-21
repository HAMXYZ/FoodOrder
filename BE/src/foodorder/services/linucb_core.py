"""Numerically stable shared LinUCB primitives for recommendation serving."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from threading import RLock
from typing import Iterable

import numpy as np

MAX_DIMENSION = 512


class LinUCBError(ValueError):
    """Invalid feature context or numerically unstable LinUCB state."""


def _finite(value: object, name: str) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise LinUCBError(f"{name} must be a finite real number")
    try:
        result = float(value)
    except (OverflowError, ValueError) as error:
        raise LinUCBError(f"{name} must be a finite real number") from error
    if not math.isfinite(result):
        raise LinUCBError(f"{name} must be a finite real number")
    return result


@dataclass(frozen=True)
class DecisionContext:
    arm_id: str
    schema_id: str
    values: tuple[float, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.arm_id, str) or not self.arm_id.strip() or len(self.arm_id) > 256:
            raise LinUCBError("Invalid arm_id")
        if not isinstance(self.schema_id, str) or not self.schema_id.strip() or len(self.schema_id) > 256:
            raise LinUCBError("Invalid schema_id")
        try:
            values = tuple(_finite(value, "context") for value in self.values)
        except TypeError as error:
            raise LinUCBError("Context must be a one-dimensional vector") from error
        if not 1 <= len(values) <= MAX_DIMENSION:
            raise LinUCBError("Invalid context dimension")
        object.__setattr__(self, "values", values)


@dataclass(frozen=True)
class ScoredArm:
    context: DecisionContext
    exploitation: float
    uncertainty: float
    exploration: float
    score: float
    model_revision: int

    @property
    def arm_id(self) -> str:
        return self.context.arm_id


class SharedLinUCB:
    """Shared A/b LinUCB model using Cholesky solves rather than inversion."""

    def __init__(
        self,
        dimension: int,
        schema_id: str,
        *,
        alpha: float = 0.25,
        regularization: float = 1.0,
        purpose: str = "serving",
    ) -> None:
        if type(dimension) is not int or not 1 <= dimension <= MAX_DIMENSION:
            raise LinUCBError("Invalid feature dimension")
        if not isinstance(schema_id, str) or not schema_id.strip():
            raise LinUCBError("Invalid schema_id")
        if purpose not in ("serving", "simulation", "learner"):
            raise LinUCBError("Unknown model purpose")
        self._dimension = dimension
        self._schema_id = schema_id
        self._alpha = _finite(alpha, "alpha")
        self._regularization = _finite(regularization, "regularization")
        self._purpose = purpose
        if self._alpha < 0 or self._regularization <= 0:
            raise LinUCBError("alpha must be >= 0 and regularization > 0")
        self._a = self._regularization * np.eye(dimension, dtype=np.float64)
        self._b = np.zeros(dimension, dtype=np.float64)
        self._revision = 0
        self._lock = RLock()
        self._factor, self._theta = self._solve_state(self._a, self._b)

    @property
    def revision(self) -> int:
        with self._lock:
            return self._revision

    @property
    def purpose(self) -> str:
        return self._purpose

    @property
    def alpha(self) -> float:
        return self._alpha

    @property
    def regularization(self) -> float:
        return self._regularization

    @property
    def a(self) -> np.ndarray:
        with self._lock:
            return self._a.copy()

    @property
    def b(self) -> np.ndarray:
        with self._lock:
            return self._b.copy()

    def _vector(self, context: DecisionContext) -> np.ndarray:
        if not isinstance(context, DecisionContext):
            raise LinUCBError("Expected DecisionContext")
        if context.schema_id != self._schema_id or len(context.values) != self._dimension:
            raise LinUCBError("Context feature schema does not match model")
        return np.asarray(context.values, dtype=np.float64)

    @staticmethod
    def _solve_state(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if not np.isfinite(a).all() or not np.isfinite(b).all() or not np.array_equal(a, a.T):
            raise LinUCBError("Invalid model state")
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                factor = np.linalg.cholesky(a)
                theta = np.linalg.solve(factor.T, np.linalg.solve(factor, b))
            if not np.isfinite(theta).all():
                raise LinUCBError("Non-finite fitted parameters")
            return factor, theta
        except (np.linalg.LinAlgError, FloatingPointError) as error:
            raise LinUCBError("Model state must be positive definite and solvable") from error

    def score(self, context: DecisionContext) -> ScoredArm:
        vector = self._vector(context)
        with self._lock:
            try:
                with np.errstate(over="raise", invalid="raise", divide="raise"):
                    direction = np.linalg.solve(self._factor, vector)
                    uncertainty = math.hypot(*direction)
                    exploitation = float(vector @ self._theta)
                    exploration = self._alpha * uncertainty
                    score = exploitation + exploration
                if not all(math.isfinite(value) for value in (
                    uncertainty, exploitation, exploration, score
                )):
                    raise LinUCBError("Non-finite LinUCB score")
            except (np.linalg.LinAlgError, FloatingPointError) as error:
                raise LinUCBError("Context causes unstable scoring") from error
            return ScoredArm(
                context, exploitation, uncertainty, exploration, score, self._revision
            )

    def rank(
        self,
        contexts: Iterable[DecisionContext],
        *,
        top_k: int | None = None,
    ) -> list[ScoredArm]:
        if top_k is not None and (type(top_k) is not int or top_k < 0):
            raise LinUCBError("top_k must be a nonnegative integer")
        scored = [self.score(context) for context in contexts]
        if len({item.arm_id for item in scored}) != len(scored):
            raise LinUCBError("Duplicate candidate arm_id")
        scored.sort(key=lambda item: (-item.score, item.arm_id))
        return scored if top_k is None else scored[:top_k]

    def update(self, context: DecisionContext, reward: float, *, weight: float = 1.0) -> None:
        if self._purpose not in ("simulation", "learner"):
            raise LinUCBError("Serving updates are disabled")
        vector = self._vector(context)
        reward = _finite(reward, "reward")
        weight = _finite(weight, "weight")
        if weight <= 0:
            raise LinUCBError("weight must be positive")
        with self._lock:
            try:
                with np.errstate(over="raise", invalid="raise"):
                    a = self._a + weight * np.outer(vector, vector)
                    b = self._b + weight * reward * vector
                factor, theta = self._solve_state(a, b)
            except FloatingPointError as error:
                raise LinUCBError("Update causes numeric overflow") from error
            self._a, self._b, self._factor, self._theta = a, b, factor, theta
            self._revision += 1

    def to_state(self) -> dict:
        with self._lock:
            return {
                "version": 1,
                "algorithm": "shared-linucb",
                "dimension": self._dimension,
                "schema_id": self._schema_id,
                "alpha": self._alpha,
                "regularization": self._regularization,
                "purpose": self._purpose,
                "revision": self._revision,
                "a": self._a.tolist(),
                "b": self._b.tolist(),
            }

    @classmethod
    def from_state(
        cls,
        state: dict,
        *,
        expected_dimension: int,
        expected_schema_id: str,
        expected_purpose: str,
    ) -> "SharedLinUCB":
        required = {
            "version", "algorithm", "dimension", "schema_id", "alpha",
            "regularization", "purpose", "revision", "a", "b",
        }
        if not isinstance(state, dict) or set(state) != required:
            raise LinUCBError("Invalid model state fields")
        if type(state["version"]) is not int or state["version"] != 1:
            raise LinUCBError("Unsupported model state version")
        if state["algorithm"] != "shared-linucb":
            raise LinUCBError("Unsupported model algorithm")
        if (
            state["dimension"] != expected_dimension
            or state["schema_id"] != expected_schema_id
            or state["purpose"] != expected_purpose
            or type(state["revision"]) is not int
            or state["revision"] < 0
        ):
            raise LinUCBError("Model schema, purpose or revision mismatch")

        model = cls(
            state["dimension"],
            state["schema_id"],
            alpha=state["alpha"],
            regularization=state["regularization"],
            purpose=state["purpose"],
        )
        try:
            a_object = np.asarray(state["a"], dtype=object)
            b_object = np.asarray(state["b"], dtype=object)
            if a_object.shape != (model._dimension, model._dimension):
                raise LinUCBError("Invalid A matrix shape")
            if b_object.shape != (model._dimension,):
                raise LinUCBError("Invalid b vector shape")
            a = np.array([_finite(value, "A") for value in a_object.flat]).reshape(
                model._dimension, model._dimension
            )
            b = np.array([_finite(value, "b") for value in b_object.flat])
        except (TypeError, ValueError, OverflowError) as error:
            if isinstance(error, LinUCBError):
                raise
            raise LinUCBError("Invalid model parameters") from error
        factor, theta = model._solve_state(a, b)
        model._a, model._b, model._factor, model._theta = a, b, factor, theta
        model._revision = state["revision"]
        return model
