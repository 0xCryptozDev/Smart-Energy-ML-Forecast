"""Persistable ML wrapper for residential solar investment predictions.

The API only calls methods on this object.  Financial outputs are never
recomputed with a payback formula in the backend or frontend.
"""

from __future__ import annotations

import numpy as np


class InvestmentModel:
    """Bundle a multi-output regressor and a viability classifier."""

    def __init__(self, regressor: object, classifier: object) -> None:
        self.regressor = regressor
        self.classifier = classifier

    def predict(self, features):
        """Return annual generation, annual savings and payback years."""
        return np.asarray(self.regressor.predict(features), dtype=float)

    def predict_worthwhile_probability(self, features):
        """Return the classifier probability for the worthwhile class."""
        probabilities = np.asarray(self.classifier.predict_proba(features), dtype=float)
        return probabilities[:, 1]

    def predict_worthwhile(self, features):
        """Return the classifier's direct class prediction."""
        return np.asarray(self.classifier.predict(features), dtype=int)
