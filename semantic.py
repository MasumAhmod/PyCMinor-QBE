
from dataclasses import dataclass
from typing import List

from ast_nodes import (
    Function,
    VariableDeclaration,
    ArrayDeclaration,
    Block,
    IfStatement,
    WhileStatement,
)
from symbol_table import SymbolTable, Symbol


@dataclass
class Diagnostic:
    code: str
    severity: str
    file: str
    line: int
    column: int
    message: str


@dataclass
class SemanticResult:
    ok: bool
    symbol_table: SymbolTable
    diagnostics: List[Diagnostic]


class SemanticAnalyzer:
    def __init__(self, file_path: str = "main.cm"):
        self.file_path = file_path
        self.symbol_table = SymbolTable()
        self.diagnostics: List[Diagnostic] = []

    def add_error(
        self,
        code: str,
        line: int,
        col: int,
        msg: str,
    ):
        self.diagnostics.append(
            Diagnostic(
                code=code,
                severity="error",
                file=self.file_path,
                line=line,
                column=col,
                message=msg,
            )
        )

    def analyze(self, program_ast) -> SemanticResult:
        declarations = getattr(program_ast, "declarations", [])

        for declaration in declarations:
            self._visit_decl(declaration)

        main_sym = self.symbol_table.global_functions.get("main")

        if not main_sym or not main_sym.is_defined:
            self.add_error(
                "E001",
                1,
                1,
                "Missing main function definition",
            )
        elif main_sym.return_type != "int" or len(main_sym.param_types) != 0:
            self.add_error(
                "E002",
                main_sym.line or 1,
                main_sym.column or 1,
                "main must be defined as 'int main(void)'",
            )

        for name, symbol in self.symbol_table.global_functions.items():
            if not symbol.is_defined:
                self.add_error(
                    "E003",
                    symbol.line or 1,
                    symbol.column or 1,
                    f"Function '{name}' declared but never defined",
                )

        ok = not any(
            diagnostic.severity == "error"
            for diagnostic in self.diagnostics
        )

        return SemanticResult(
            ok=ok,
            symbol_table=self.symbol_table,
            diagnostics=self.diagnostics,
        )

    def _visit_decl(self, decl):
        if isinstance(decl, Function):
            self._visit_function(decl)

        elif isinstance(decl, VariableDeclaration):
            self._declare_variable(
                decl.name,
                decl.var_type,
                "global",
            )

        elif isinstance(decl, ArrayDeclaration):
            self._declare_variable(
                decl.name,
                decl.element_type,
                "global",
            )

    def _visit_function(self, function: Function):
        parameter_types = [
            parameter.param_type
            for parameter in function.parameters
        ]

        is_defined = function.body is not None

        symbol, error = self.symbol_table.declare_function(
            name=function.name,
            return_type=function.return_type,
            param_types=parameter_types,
            line=1,
            col=1,
            is_defined=is_defined,
        )

        if error:
            self.add_error(
                "E004",
                1,
                1,
                error,
            )
            return

        if not is_defined:
            return

        self.symbol_table.enter_scope()

        try:
            for parameter in function.parameters:
                self._declare_variable(
                    parameter.name,
                    parameter.param_type,
                    "parameter",
                )

            self._visit_statement(function.body)

        finally:
            self.symbol_table.exit_scope()

    def _declare_variable(
        self,
        name: str,
        type_name: str,
        kind: str,
    ):
        symbol = self.symbol_table.declare_variable(
            name=name,
            type_name=type_name,
            kind=kind,
            line=1,
            col=1,
        )

        if symbol is None:
            self.add_error(
                "E005",
                1,
                1,
                f"Duplicate declaration of variable '{name}'",
            )

    def _visit_statement(self, statement):
        if statement is None:
            return

        if isinstance(statement, Block):
            self.symbol_table.enter_scope()

            try:
                for child in statement.statements:
                    self._visit_statement(child)
            finally:
                self.symbol_table.exit_scope()

        elif isinstance(statement, VariableDeclaration):
            self._declare_variable(
                statement.name,
                statement.var_type,
                "local",
            )

        elif isinstance(statement, ArrayDeclaration):
            self._declare_variable(
                statement.name,
                statement.element_type,
                "local",
            )

        elif isinstance(statement, IfStatement):
            self._visit_statement(statement.then_branch)

            if statement.else_branch is not None:
                self._visit_statement(statement.else_branch)

        elif isinstance(statement, WhileStatement):
            self._visit_statement(statement.body)

    def dump_symbols(self):
        print("--- Symbol Table Dump ---")

        for name, symbol in self.symbol_table.global_functions.items():
            print(
                f"Function: {name} | "
                f"Return: {symbol.return_type} | "
                f"Params: {symbol.param_types} | "
                f"Defined: {symbol.is_defined}"
            )


def analyze(
    program_ast,
    file_path: str = "main.cm",
) -> SemanticResult:
    analyzer = SemanticAnalyzer(file_path=file_path)
    return analyzer.analyze(program_ast)


def dump_symbols(semantic_result: SemanticResult):
    print("--- Symbol Table Dump ---")

    for name, symbol in semantic_result.symbol_table.global_functions.items():
        print(
            f"Function: {name} | "
            f"Return: {symbol.return_type} | "
            f"Params: {symbol.param_types} | "
            f"Defined: {symbol.is_defined}"
        )
