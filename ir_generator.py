"""
ir_generator.py

Converts the PyCMinor AST into QBE Intermediate Language (IL).

Supported:
- int and bool values
- Function declarations and parameters
- Local variables
- Fixed-size arrays
- Arithmetic and comparison expressions
- Logical expressions
- Assignments
- Function calls
- If/else statements
- While loops
- Return statements

Requires:
    ast_nodes.py
"""

import re
from typing import Dict, List, Optional

from ast_nodes import (
    Program,
    Function,
    Parameter,
    VariableDeclaration,
    ArrayDeclaration,
    ArrayAccess,
    Block,
    ExpressionStatement,
    ReturnStatement,
    IfStatement,
    WhileStatement,
    BinaryExpression,
    UnaryExpression,
    AssignmentExpression,
    VariableExpression,
    IntegerLiteral,
    BooleanLiteral,
    CallExpression,
)


class IRGenerationError(Exception):
    """Raised when the AST cannot be translated into QBE IL."""


class IRGenerator:
    TYPE_MAP = {
        "int": "w",
        "bool": "w",
        "void": "void",
    }

    COMPARISON_OPERATORS = {
        "==": "ceqw",
        "!=": "cnew",
        "<": "csltw",
        "<=": "cslew",
        ">": "csgtw",
        ">=": "csgew",
    }

    ARITHMETIC_OPERATORS = {
        "+": "add",
        "-": "sub",
        "*": "mul",
        "/": "div",
        "%": "rem",
        "&": "and",
        "|": "or",
        "^": "xor",
        "<<": "shl",
        ">>": "sar",
    }

    def __init__(self):
        self.lines: List[str] = []
        self.temp_counter = 0
        self.label_counter = 0

        # Each scope maps a source variable name to its QBE address.
        self.scopes: List[Dict[str, str]] = []

        self.current_function: Optional[str] = None
        self.current_return_type: Optional[str] = None
        self.block_terminated = False

        self.function_names = set()
        self.function_return_types: Dict[str, str] = {}

    # ---------------------------------------------------------
    # Public API
    # ---------------------------------------------------------

    def generate(self, program: Program) -> str:
        """Generate QBE IL from a Program AST."""

        if not isinstance(program, Program):
            raise IRGenerationError(
                "IRGenerator.generate() expects a Program AST node."
            )

        self._reset()

        # Register functions before generating bodies so that
        # forward function calls can be resolved.
        for declaration in program.declarations:
            if isinstance(declaration, Function):
                if declaration.name in self.function_names:
                    raise IRGenerationError(
                        f"Duplicate function definition: {declaration.name}"
                    )

                self.function_names.add(declaration.name)
                self.function_return_types[declaration.name] = (
                    declaration.return_type
                )

            elif isinstance(declaration, (VariableDeclaration, ArrayDeclaration)):
                raise IRGenerationError(
                    "Global variables are not supported yet: "
                    f"{declaration.name}"
                )

            else:
                raise IRGenerationError(
                    "Unsupported top-level declaration: "
                    f"{type(declaration).__name__}"
                )

        for declaration in program.declarations:
            if isinstance(declaration, Function):
                self._generate_function(declaration)

        return "\n".join(self.lines).rstrip() + "\n"

    def generate_ir(self, program: Program) -> str:
        """Alias for generate()."""
        return self.generate(program)

    # ---------------------------------------------------------
    # Reset and output helpers
    # ---------------------------------------------------------

    def _reset(self):
        self.lines = []
        self.temp_counter = 0
        self.label_counter = 0
        self.scopes = []
        self.current_function = None
        self.current_return_type = None
        self.block_terminated = False
        self.function_names = set()
        self.function_return_types = {}

    def _emit(self, line: str):
        self.lines.append(line)

    def _new_temp(self) -> str:
        name = f"%t{self.temp_counter}"
        self.temp_counter += 1
        return name

    def _new_label(self, prefix: str = "block") -> str:
        name = f"@{prefix}_{self.label_counter}"
        self.label_counter += 1
        return name

    @staticmethod
    def _safe_function_name(name: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9_.$]", "_", name)

        if not safe or safe[0].isdigit():
            safe = "_" + safe

        return "$" + safe

    @staticmethod
    def _qbe_type(source_type: str) -> str:
        try:
            return IRGenerator.TYPE_MAP[source_type]
        except KeyError:
            raise IRGenerationError(
                f"Unsupported data type: {source_type}"
            )

    def _ensure_open_block(self):
        if self.block_terminated:
            label = self._new_label("unreachable")
            self._emit(f"{label}")
            self.block_terminated = False

    def _push_scope(self):
        self.scopes.append({})

    def _pop_scope(self):
        if self.scopes:
            self.scopes.pop()

    def _declare_variable(self, name: str, address: str):
        if not self.scopes:
            raise IRGenerationError("No active variable scope.")

        current_scope = self.scopes[-1]

        if name in current_scope:
            raise IRGenerationError(
                f"Variable '{name}' is already declared in this scope."
            )

        current_scope[name] = address

    def _lookup_variable(self, name: str) -> str:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]

        raise IRGenerationError(
            f"Undeclared variable: '{name}'"
        )

    # ---------------------------------------------------------
    # Function generation
    # ---------------------------------------------------------

    def _generate_function(self, function: Function):
        if function.body is None:
            raise IRGenerationError(
                f"Function '{function.name}' has no body."
            )

        if function.return_type not in ("int", "bool", "void"):
            raise IRGenerationError(
                f"Unsupported return type '{function.return_type}' "
                f"in function '{function.name}'."
            )

        self.current_function = function.name
        self.current_return_type = function.return_type
        self.block_terminated = False

        return_type = self._qbe_type(function.return_type)
        function_name = self._safe_function_name(function.name)

        parameter_names = set()
        parameter_parts = []

        for index, parameter in enumerate(function.parameters):
            if parameter.param_type not in ("int", "bool"):
                raise IRGenerationError(
                    f"Unsupported parameter type '{parameter.param_type}' "
                    f"in function '{function.name}'."
                )

            if parameter.name in parameter_names:
                raise IRGenerationError(
                    f"Duplicate parameter '{parameter.name}' "
                    f"in function '{function.name}'."
                )

            parameter_names.add(parameter.name)
            parameter_parts.append(
                f"{self._qbe_type(parameter.param_type)} %arg{index}"
            )

        signature = ", ".join(parameter_parts)

        self._emit(
            f"export function {return_type} {function_name}({signature}) {{"
        )

        self._emit("@start")

        self._push_scope()

        # Parameters are copied into stack slots so that assignments
        # to parameters work in the same way as local variables.
        for index, parameter in enumerate(function.parameters):
            address = self._new_temp()

            self._emit(f"    {address} =l alloc4 4")
            self._emit(
                f"    storew %arg{index}, {address}"
            )

            self._declare_variable(parameter.name, address)

        self._generate_statement(function.body)

        # Ensure every function has a valid terminating instruction.
        if not self.block_terminated:
            if function.return_type == "void":
                self._emit("    ret")
            else:
                self._emit("    ret 0")

            self.block_terminated = True

        self._pop_scope()

        self._emit("}")
        self._emit("")

        self.current_function = None
        self.current_return_type = None
        self.block_terminated = False

    # ---------------------------------------------------------
    # Statement generation
    # ---------------------------------------------------------

    def _generate_statement(self, node):
        if node is None:
            return

        self._ensure_open_block()

        if isinstance(node, Block):
            self._push_scope()

            for statement in node.statements:
                if self.block_terminated:
                    break

                self._generate_statement(statement)

            self._pop_scope()

        elif isinstance(node, VariableDeclaration):
            self._generate_variable_declaration(node)

        elif isinstance(node, ArrayDeclaration):
            self._generate_array_declaration(node)

        elif isinstance(node, ExpressionStatement):
            if node.expression is not None:
                self._generate_expression(node.expression)

        elif isinstance(node, ReturnStatement):
            self._generate_return(node)

        elif isinstance(node, IfStatement):
            self._generate_if(node)

        elif isinstance(node, WhileStatement):
            self._generate_while(node)

        else:
            raise IRGenerationError(
                f"Unsupported statement: {type(node).__name__}"
            )

    def _generate_variable_declaration(
        self,
        declaration: VariableDeclaration
    ):
        if declaration.var_type not in ("int", "bool"):
            raise IRGenerationError(
                f"Unsupported variable type: {declaration.var_type}"
            )

        address = self._new_temp()

        self._emit(f"    {address} =l alloc4 4")
        self._declare_variable(declaration.name, address)

        if declaration.initializer is not None:
            value = self._generate_expression(declaration.initializer)

            if value is None:
                raise IRGenerationError(
                    f"Invalid initializer for '{declaration.name}'."
                )

            self._emit(
                f"    storew {value}, {address}"
            )
        else:
            self._emit(
                f"    storew 0, {address}"
            )

    def _generate_array_declaration(
        self,
        declaration: ArrayDeclaration
    ):
        if declaration.element_type not in ("int", "bool"):
            raise IRGenerationError(
                f"Unsupported array element type: {declaration.element_type}"
            )

        if declaration.size is None or declaration.size <= 0:
            raise IRGenerationError(
                f"Array '{declaration.name}' must have a positive fixed size."
            )

        address = self._new_temp()
        allocation_size = declaration.size * 4

        self._emit(
            f"    {address} =l alloc4 {allocation_size}"
        )

        self._declare_variable(declaration.name, address)

        # Initialize all elements to zero.
        for index in range(declaration.size):
            element_address = self._array_element_address(
                address,
                str(index)
            )

            self._emit(
                f"    storew 0, {element_address}"
            )

    def _generate_return(self, statement: ReturnStatement):
        if self.current_return_type is None:
            raise IRGenerationError("Return statement outside a function.")

        if self.current_return_type == "void":
            if statement.expression is not None:
                raise IRGenerationError(
                    "A void function cannot return a value."
                )

            self._emit("    ret")

        else:
            if statement.expression is None:
                raise IRGenerationError(
                    "A non-void function must return a value."
                )

            value = self._generate_expression(statement.expression)

            if value is None:
                raise IRGenerationError(
                    "Cannot return a void expression."
                )

            self._emit(f"    ret {value}")

        self.block_terminated = True

    # ---------------------------------------------------------
    # Conditional statements
    # ---------------------------------------------------------

    def _generate_if(self, statement: IfStatement):
        condition = self._generate_expression(statement.condition)

        if condition is None:
            raise IRGenerationError("Invalid if condition.")

        true_label = self._new_label("if_true")
        false_label = self._new_label("if_false")
        end_label = self._new_label("if_end")

        self._emit(
            f"    jnz {condition}, {true_label}, {false_label}"
        )
        self.block_terminated = True

        # Then branch
        self._emit(true_label)
        self.block_terminated = False

        self._generate_statement(statement.then_branch)

        then_terminated = self.block_terminated

        if not then_terminated:
            self._emit(f"    jmp {end_label}")
            self.block_terminated = True

        # Else branch
        self._emit(false_label)
        self.block_terminated = False

        if statement.else_branch is not None:
            self._generate_statement(statement.else_branch)

        else_terminated = self.block_terminated

        if not else_terminated:
            self._emit(f"    jmp {end_label}")
            self.block_terminated = True

        if not then_terminated or not else_terminated:
            self._emit(end_label)
            self.block_terminated = False
        else:
            self.block_terminated = True

    # ---------------------------------------------------------
    # While loops
    # ---------------------------------------------------------

    def _generate_while(self, statement: WhileStatement):
        condition_label = self._new_label("while_condition")
        body_label = self._new_label("while_body")
        end_label = self._new_label("while_end")

        self._emit(f"    jmp {condition_label}")
        self.block_terminated = True

        self._emit(condition_label)
        self.block_terminated = False

        condition = self._generate_expression(statement.condition)

        if condition is None:
            raise IRGenerationError("Invalid while condition.")

        self._emit(
            f"    jnz {condition}, {body_label}, {end_label}"
        )
        self.block_terminated = True

        self._emit(body_label)
        self.block_terminated = False

        self._generate_statement(statement.body)

        if not self.block_terminated:
            self._emit(f"    jmp {condition_label}")

        self._emit(end_label)
        self.block_terminated = False

    # ---------------------------------------------------------
    # Expression generation
    # ---------------------------------------------------------

    def _generate_expression(self, node) -> Optional[str]:
        if isinstance(node, IntegerLiteral):
            return str(int(node.value))

        if isinstance(node, BooleanLiteral):
            return "1" if node.value else "0"

        if isinstance(node, VariableExpression):
            address = self._lookup_variable(node.name)
            result = self._new_temp()

            self._emit(
                f"    {result} =w loadw {address}"
            )

            return result

        if isinstance(node, ArrayAccess):
            address = self._lookup_variable(node.array_name)
            index = self._generate_expression(node.index)

            if index is None:
                raise IRGenerationError("Invalid array index.")

            element_address = self._array_element_address(
                address,
                index
            )

            result = self._new_temp()

            self._emit(
                f"    {result} =w loadw {element_address}"
            )

            return result

        if isinstance(node, BinaryExpression):
            return self._generate_binary_expression(node)

        if isinstance(node, UnaryExpression):
            return self._generate_unary_expression(node)

        if isinstance(node, AssignmentExpression):
            return self._generate_assignment(node)

        if isinstance(node, CallExpression):
            return self._generate_call(node)

        raise IRGenerationError(
            f"Unsupported expression: {type(node).__name__}"
        )

    def _generate_binary_expression(
        self,
        expression: BinaryExpression
    ) -> str:
        operator = expression.operator

        left = self._generate_expression(expression.left)
        right = self._generate_expression(expression.right)

        if left is None or right is None:
            raise IRGenerationError(
                f"Invalid operands for operator '{operator}'."
            )

        result = self._new_temp()

        if operator in self.ARITHMETIC_OPERATORS:
            operation = self.ARITHMETIC_OPERATORS[operator]

            self._emit(
                f"    {result} =w {operation} {left}, {right}"
            )

        elif operator in self.COMPARISON_OPERATORS:
            operation = self.COMPARISON_OPERATORS[operator]

            self._emit(
                f"    {result} =w {operation} {left}, {right}"
            )

        elif operator == "&&":
            left_bool = self._to_boolean(left)
            right_bool = self._to_boolean(right)

            self._emit(
                f"    {result} =w and {left_bool}, {right_bool}"
            )

        elif operator == "||":
            left_bool = self._to_boolean(left)
            right_bool = self._to_boolean(right)

            self._emit(
                f"    {result} =w or {left_bool}, {right_bool}"
            )

        else:
            raise IRGenerationError(
                f"Unsupported binary operator: {operator}"
            )

        return result

    def _generate_unary_expression(
        self,
        expression: UnaryExpression
    ) -> str:
        operand = self._generate_expression(expression.operand)

        if operand is None:
            raise IRGenerationError(
                f"Invalid operand for unary operator '{expression.operator}'."
            )

        result = self._new_temp()

        if expression.operator == "-":
            self._emit(
                f"    {result} =w neg {operand}"
            )

        elif expression.operator == "!":
            self._emit(
                f"    {result} =w ceqw {operand}, 0"
            )

        else:
            raise IRGenerationError(
                f"Unsupported unary operator: {expression.operator}"
            )

        return result

    def _generate_assignment(
        self,
        expression: AssignmentExpression
    ) -> str:
        value = self._generate_expression(expression.value)

        if value is None:
            raise IRGenerationError(
                "Cannot assign a void expression."
            )

        if isinstance(expression.target, VariableExpression):
            address = self._lookup_variable(
                expression.target.name
            )

        elif isinstance(expression.target, ArrayAccess):
            base_address = self._lookup_variable(
                expression.target.array_name
            )

            index = self._generate_expression(
                expression.target.index
            )

            if index is None:
                raise IRGenerationError("Invalid array assignment index.")

            address = self._array_element_address(
                base_address,
                index
            )

        else:
            raise IRGenerationError(
                "Invalid assignment target: "
                f"{type(expression.target).__name__}"
            )

        self._emit(
            f"    storew {value}, {address}"
        )

        return value

    def _generate_call(
        self,
        expression: CallExpression
    ) -> Optional[str]:
        function_name = expression.function_name

        if function_name not in self.function_names:
            raise IRGenerationError(
                f"Call to undefined function: '{function_name}'"
            )

        argument_values = []

        for argument in expression.arguments:
            value = self._generate_expression(argument)

            if value is None:
                raise IRGenerationError(
                    f"Invalid argument in call to '{function_name}'."
                )

            argument_values.append(value)

        arguments = ", ".join(
            f"w {value}" for value in argument_values
        )

        qbe_name = self._safe_function_name(function_name)
        return_type = self.function_return_types[function_name]

        if return_type == "void":
            self._emit(
                f"    call {qbe_name}({arguments})"
            )
            return None

        result = self._new_temp()

        self._emit(
            f"    {result} =w call {qbe_name}({arguments})"
        )

        return result

    # ---------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------

    def _to_boolean(self, value: str) -> str:
        """Convert an integer value to a QBE boolean (0 or 1)."""

        result = self._new_temp()

        self._emit(
            f"    {result} =w cnew {value}, 0"
        )

        return result

    def _array_element_address(
        self,
        base_address: str,
        index: str
    ) -> str:
        """Calculate the address of a 4-byte array element."""

        index_64 = self._new_temp()
        offset = self._new_temp()
        address = self._new_temp()

        self._emit(
            f"    {index_64} =l extsw {index}"
        )

        self._emit(
            f"    {offset} =l mul {index_64}, 4"
        )

        self._emit(
            f"    {address} =l add {base_address}, {offset}"
        )

        return address


def generate_ir(program: Program) -> str:
    """Convenience function for generating QBE IL."""

    return IRGenerator().generate(program)


if __name__ == "__main__":
    from parser import parse

    source = """
    int main() {
        int number = 10;
        int result = number + 20;
        return result;
    }
    """

    ast = parse(source)
    print(generate_ir(ast))