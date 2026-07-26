from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node


@ui(
    code={
        "input_type": "text_field",
        "min_lines": 1,
        "max_lines": 10000,
        "allow_link": False,
        "placeholder": "Please enter code",
    }
)
class CodeInputModel(BaseModel):
    code: str = Field(default="", title="策略代码")


class CodeOutputModel(BaseModel):
    code: str = Field(default="", title="策略代码")


@work_node(name="Python代码输入", group="01-基础工具", type="code", box_color="green")
class CodeControl(BaseWorkNode):
    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return CodeInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return CodeOutputModel

    def run(self, input: BaseModel) -> type[BaseModel] | None:
        return CodeOutputModel(code=input.code)
