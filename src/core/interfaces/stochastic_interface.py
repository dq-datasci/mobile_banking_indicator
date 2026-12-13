from abc import ABC, abstractmethod
import pandas as pd


class IStochasticModel(ABC):
    """
    Interface for Stochastic Mathematical Models (Markov Chains, Queuing Theory, etc.)
    Enforces Open/Closed Principle (OCP).
    """

    @abstractmethod
    def calculate(self, df: pd.DataFrame, reviews: pd.DataFrame | None = None) -> dict:
        """
        Calculates stochastic probabilities based on the aggregated dataframe (Aggr_NPS) and,
        when available, the individual reviews (Fact_Reviews + bank_name).
        Must return a dictionary with the specific metrics.
        """
        pass
