from pydantic import BaseModel, Field

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node


@ui(
    formulas={
        "input_type": "text_field",
        "min_lines": 1,
        "max_lines": 50,
        "width": "300",
        "allow_link": False,
        "placeholder": "Please enter factors",
    }
)
class FormulaInputModel(BaseModel):
    formulas: str = Field(default="", title="公式")


class FormulaOutputModel(BaseModel):
    formulas: str = Field(default="", title="公式")


@work_node(name="公式输入", group="02-特征工程", type="general", box_color="green")
class FormulaControl(BaseWorkNode):
    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FormulaInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FormulaOutputModel

    def run(self, input: BaseModel) -> type[BaseModel] | None:
        return FormulaOutputModel(formulas=input.formulas)
