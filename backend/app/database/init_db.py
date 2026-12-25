from app.database.connection import engine, Base

# Core models
from app.models import User, DataSource, ProcessingJob

# Data cleaning models
from app.data_cleaning.database_models import (
    CleaningJobRecord,
    CleaningResultRecord,
    CleaningLineageRecord,
)

# Data analytics models
from app.data_analytics.database_models import AnalyticsReportRecord

# Data integration models
from app.data_integration.database_models import (
    IntegrationJobRecord,
    IntegrationJobSourceRecord,
    IntegrationResultRecord,
    IntegrationLineageRecord,
)

# Security and governance models
from app.security.database_models import (
    UserCredential,
    UserRoleAssignment,
    DatasetAccessGrant,
    DatasetClassification,
    ColumnClassification,
    AuditEvent,
    RetentionPolicy,
)

# Workflow models
from app.workflow.database_models import (
    WorkflowDefinitionRecord,
    WorkflowRunRecord,
    WorkflowTaskRecord,
    WorkflowRunEventRecord,
)


def initialize_database():
    Base.metadata.create_all(bind=engine)
