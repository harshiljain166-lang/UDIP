from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WorkflowNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)
    task_type: str = Field(min_length=1, max_length=100)
    configuration: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)


class WorkflowDefinitionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    nodes: list[WorkflowNode] = Field(min_length=1)


class WorkflowValidationResponse(BaseModel):
    valid: bool
    workflow_name: str
    node_count: int
    execution_order: list[str]
    message: str


class WorkflowDefinitionResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    version: int
    is_active: bool
