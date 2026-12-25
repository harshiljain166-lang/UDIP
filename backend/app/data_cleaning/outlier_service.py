from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.outlier_treatment import apply_outlier_treatment


def treat_outliers(
    dataframe,
    configuration: CleaningConfiguration,
) -> dict:
    """Apply outlier treatment using CleaningConfiguration."""

    if not isinstance(configuration, CleaningConfiguration):
        raise TypeError("configuration must be a CleaningConfiguration.")

    options = configuration.options or {}

    return apply_outlier_treatment(
        dataframe=dataframe,
        treatment=configuration.outlier_strategy,
        method=options.get("outlier_method", "iqr"),
        selected_columns=configuration.selected_columns or None,
        iqr_multiplier=options.get("iqr_multiplier", 1.5),
        zscore_threshold=options.get("zscore_threshold", 3.0),
    )
