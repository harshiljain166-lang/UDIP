from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.duplicate_treatment import apply_duplicate_treatment


def treat_duplicates(dataframe, configuration: CleaningConfiguration) -> dict:
    """Apply duplicate handling using the shared cleaning configuration."""

    if not isinstance(configuration, CleaningConfiguration):
        raise TypeError("configuration must be a CleaningConfiguration.")

    strategy = configuration.duplicate_strategy

    keep = configuration.options.get("duplicate_keep", "first")

    return apply_duplicate_treatment(
        dataframe=dataframe,
        strategy=strategy,
        selected_columns=configuration.selected_columns,
        keep=keep,
    )
