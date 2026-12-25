from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.type_conversion import apply_type_conversions


def convert_data_types(dataframe, configuration: CleaningConfiguration) -> dict:
    """Apply configured data type conversions."""

    if not isinstance(configuration, CleaningConfiguration):
        raise TypeError("configuration must be a CleaningConfiguration.")

    options = configuration.options or {}

    return apply_type_conversions(
        dataframe=dataframe,
        conversions=configuration.type_conversions,
        errors=options.get("conversion_errors", "coerce"),
        date_formats=options.get("date_formats", {}),
    )
