import pandas as pd

from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.missing_value_treatment import (
    apply_missing_value_treatment,
)


def treat_missing_values(
    dataframe: pd.DataFrame,
    configuration: CleaningConfiguration,
) -> dict:
    """Apply the user's missing-value configuration."""

    if not isinstance(configuration, CleaningConfiguration):
        raise TypeError(
            "configuration must be a CleaningConfiguration instance."
        )

    return apply_missing_value_treatment(
        dataframe=dataframe,
        strategy=configuration.missing_value_strategy,
        selected_columns=configuration.selected_columns,
        fill_value=configuration.fill_constant,
    )
