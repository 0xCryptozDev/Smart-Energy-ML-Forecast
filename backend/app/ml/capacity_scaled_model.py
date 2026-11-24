"""Capacity-normalized regressors used by residential forecast artifacts."""

from __future__ import annotations

import numpy as np


class CapacityScaledRegressor:
    """Predict measured yield per kWp and return an absolute system value.

    The wrapped estimator is trained on a target normalized by measured system
    nameplate capacity.  Scaling and the physical hourly ceiling therefore live
    inside the persisted model's ``predict`` contract, not in API/UI logic.
    """

    def __init__(self, estimator, capacity_column: str = "capacity_kwp", max_yield_per_kwp: float | None = None):
        self.estimator = estimator
        self.capacity_column = capacity_column
        self.max_yield_per_kwp = max_yield_per_kwp

    def predict(self, features):
        normalized = np.asarray(self.estimator.predict(features), dtype=float)
        upper = np.inf if self.max_yield_per_kwp is None else self.max_yield_per_kwp
        normalized = np.clip(normalized, 0.0, upper)
        capacity = np.asarray(features[self.capacity_column], dtype=float)
        return normalized * capacity
