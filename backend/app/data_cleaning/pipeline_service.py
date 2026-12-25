from app.data_cleaning.models import CleaningConfiguration
from app.data_cleaning.cleaning_pipeline import execute_cleaning_pipeline


def run_cleaning_pipeline(
    dataframe,
    configuration: CleaningConfiguration,
    pipeline_order=None,
    stop_on_error=True,
):
    """Public service interface for the cleaning pipeline."""

    return execute_cleaning_pipeline(
        dataframe=dataframe,
        configuration=configuration,
        pipeline_order=pipeline_order,
        stop_on_error=stop_on_error,
    )
