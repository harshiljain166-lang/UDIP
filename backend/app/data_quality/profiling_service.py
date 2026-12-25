from pandas import DataFrame

from app.data_quality.statistical_profiling import profile_dataframe


def generate_statistical_profile(
    dataframe: DataFrame,
    top_n: int = 10,
) -> dict:
    """
    Service interface for the statistical profiling engine.
    """
    return profile_dataframe(
        dataframe=dataframe,
        top_n=top_n,
    )
