from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.data_transformation import apply_transformations


def transform_dataframe(
    dataframe,
    configuration: CleaningConfiguration,
) -> dict:
    """Apply transformations using CleaningConfiguration.options."""

    if not isinstance(configuration, CleaningConfiguration):
        raise TypeError("configuration must be a CleaningConfiguration.")

    options = configuration.options or {}
    transformations = options.get("transformations")

    return apply_transformations(
        dataframe=dataframe,
        transformations=transformations,
        selected_columns=configuration.selected_columns or None,
    )
