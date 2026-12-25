from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.text_standardization import apply_text_standardization


def standardize_dataframe_text(
    dataframe,
    configuration: CleaningConfiguration,
) -> dict:
    """Apply text standardization using CleaningConfiguration."""

    if not isinstance(configuration, CleaningConfiguration):
        raise TypeError("configuration must be a CleaningConfiguration.")

    options = configuration.options or {}

    return apply_text_standardization(
        dataframe=dataframe,
        selected_columns=configuration.selected_columns or None,
        trim_whitespace=configuration.trim_whitespace,
        normalize_spaces=options.get("normalize_spaces", True),
        case_normalization=configuration.case_normalization,
        remove_special_characters=options.get(
            "remove_special_characters", False
        ),
        remove_punctuation=options.get("remove_punctuation", False),
        normalize_unicode=options.get("normalize_unicode", True),
        replacements=options.get("text_replacements", {}),
    )
