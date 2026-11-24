import numpy as np
import pandas as pd

from app.ml.capacity_scaled_model import CapacityScaledRegressor


class FixedEstimator:
    def __init__(self, values):
        self.values = values

    def predict(self, features):
        return np.asarray(self.values, dtype=float)


def test_capacity_scaled_regressor_scales_normalized_prediction():
    model = CapacityScaledRegressor(FixedEstimator([0.25, 0.5]))
    frame = pd.DataFrame({"capacity_kwp": [2.0, 6.0]})
    assert model.predict(frame).tolist() == [0.5, 3.0]


def test_hourly_capacity_scaled_regressor_enforces_physical_ceiling():
    model = CapacityScaledRegressor(FixedEstimator([-0.2, 1.4]), max_yield_per_kwp=1.0)
    frame = pd.DataFrame({"capacity_kwp": [3.0, 3.0]})
    assert model.predict(frame).tolist() == [0.0, 3.0]
