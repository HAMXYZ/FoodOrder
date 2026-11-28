"""Shared catalog features plus user-history context for LinUCB recommendations."""
from dataclasses import dataclass
import math
import numpy as np
from foodorder.config.catalog import CATEGORIES, INGREDIENTS

FEATURE_SIZE = 8 + len(CATEGORIES) + len(INGREDIENTS)
HISTORY_CATEGORY_SIZE = len(CATEGORIES) + 1
CONTEXT_FEATURE_SIZE = FEATURE_SIZE + HISTORY_CATEGORY_SIZE + 5
CONTEXT_SCHEMA_ID = "foodorder.contextual-catalog-v1"


@dataclass(frozen=True)
class HistoryProfile:
    category_frequencies: tuple[float, ...]
    numeric_means: tuple[float | None, ...]
    observation_count: int


def _normalized_numbers(dish):
    calories, spice, vegetarian = (
        dish.get(k) for k in ["calories", "spiciness_level", "is_vegetarian"]
    )
    price = float(dish["base_price"])
    if not math.isfinite(price) or price < 0:
        raise ValueError("base_price must be finite and nonnegative")
    if calories is not None and (
        isinstance(calories, bool)
        or not isinstance(calories, (int, float))
        or not math.isfinite(float(calories))
        or calories < 0
    ):
        raise ValueError("calories must be finite and nonnegative")
    if spice is not None and (type(spice) is not int or not 0 <= spice <= 3):
        raise ValueError("spiciness_level must be an integer from 0 to 3")
    if vegetarian is not None and type(vegetarian) is not bool:
        raise ValueError("is_vegetarian must be a bool or missing")
    return (
        min(price / 250000, 1.0),
        None if calories is None else min(float(calories) / 1000, 1.0),
        None if spice is None else float(spice) / 3,
        None if vegetarian is None else float(vegetarian is True),
    )


def history_profile(dishes):
    """Summarize observed dish snapshots; this is context, not a reward signal."""
    counts = [0] * HISTORY_CATEGORY_SIZE
    sums = [0.0] * 4
    numeric_counts = [0] * 4
    observations = 0
    category_indexes = {category: index for index, category in enumerate(CATEGORIES)}

    for dish in dishes:
        category = next(iter(dish.get("categories", [])), None)
        counts[category_indexes.get(category, len(CATEGORIES))] += 1
        for index, value in enumerate(_normalized_numbers(dish)):
            if value is not None:
                sums[index] += value
                numeric_counts[index] += 1
        observations += 1

    frequencies = tuple(value / observations for value in counts) if observations else tuple(
        0.0 for _ in counts
    )
    means = tuple(
        total / count if count else None
        for total, count in zip(sums, numeric_counts)
    )
    return HistoryProfile(frequencies, means, observations)


def contextual_vector(dish, profile):
    """Append B's history affinity/similarity context to A's existing features."""
    category_indexes = {category: index for index, category in enumerate(CATEGORIES)}
    category = next(iter(dish.get("categories", [])), None)
    category_index = category_indexes.get(category, len(CATEGORIES))
    one_hot = tuple(float(index == category_index) for index in range(HISTORY_CATEGORY_SIZE))
    numbers = _normalized_numbers(dish)
    affinity = tuple(
        value * frequency
        for value, frequency in zip(one_hot, profile.category_frequencies)
    )
    similarities = tuple(
        0.0 if value is None or mean is None else 1.0 - abs(value - mean)
        for value, mean in zip(numbers, profile.numeric_means)
    )
    return np.concatenate((
        vector(dish),
        np.asarray(affinity + similarities + (float(profile.observation_count > 0),)),
    ))

def vector(dish):
    calories,spice,vegetarian=(dish.get(k) for k in ["calories","spiciness_level","is_vegetarian"])
    return np.array([1.,min(float(dish["base_price"])/250000,1.),min(float(calories or 0)/1000,1.),
        float(spice or 0)/3,float(vegetarian is True),float(calories is not None),float(spice is not None),float(vegetarian is not None)]
        + [float(c in dish.get("categories",[])) for c in CATEGORIES]
        + [float(c==dish.get("main_ingredient")) for c in INGREDIENTS])

def fit(rows, dishes):
    a,b=np.eye(FEATURE_SIZE),np.zeros(FEATURE_SIZE)
    for row in rows:
        x=vector(dishes[int(row["dish_id"])])
        a+=np.outer(x,x);b+=((int(row["rating"])-3)/2)*x
    return a,b
