
import pytest

from parser import parse, ParserError
from ast_nodes import (
    Program,
    Function,
    FunctionPrototype,
    VariableDeclaration,
    ArrayDeclaration,
    ReturnStatement,
    IfStatement,
    WhileStatement,
    ForStatement,
    BreakStatement,
    ContinueStatement,
    BinaryExpression,
    UnaryExpression,
    AssignmentExpression,
    VariableExpression,
    IntegerLiteral,
    BooleanLiteral,
    CallExpression,
    ArrayAccess,
    Block,
)


def test_empty_program():
    ast = parse("")
    assert isinstance(ast, Program)
    assert ast.declarations == []


def test_global_variable_declaration():
    ast = parse("int x;")
    declaration = ast.declarations[0]

    assert isinstance(declaration, VariableDeclaration)
    assert declaration.name == "x"
    assert declaration.var_type == "int"


def test_global_variable_initializer():
    ast = parse("int x = 10;")
    declaration = ast.declarations[0]

    assert declaration.initializer.value == 10


def test_array_declaration():
    ast = parse("int arr[10];")
    declaration = ast.declarations[0]

    assert isinstance(declaration, ArrayDeclaration)
    assert declaration.name == "arr"
    assert declaration.size == 10


def test_unsized_array_declaration():
    ast = parse("int arr[];")
    assert ast.declarations[0].size is None


def test_function_prototype():
    ast = parse("int add(int, int);")
    function = ast.declarations[0]

    assert isinstance(function, FunctionPrototype)
    assert function.name == "add"
    assert len(function.parameters) == 2


def test_void_function_prototype():
    ast = parse("void display(void);")

    assert isinstance(ast.declarations[0], FunctionPrototype)
    assert ast.declarations[0].parameters == []


def test_function_definition():
    ast = parse("""
        int add(int a, int b) {
            return a + b;
        }
    """)

    function = ast.declarations[0]

    assert isinstance(function, Function)
    assert function.name == "add"
    assert len(function.parameters) == 2
    assert isinstance(function.body, Block)


def test_void_function_definition():
    ast = parse("""
        void display(void) {
            return;
        }
    """)

    assert isinstance(ast.declarations[0], Function)


def test_function_definition_requires_parameter_names():
    with pytest.raises(ParserError):
        parse("""
            int add(int, int) {
                return 0;
            }
        """)


def test_return_statement():
    ast = parse("""
        int main(void) {
            return 10;
        }
    """)

    statement = ast.declarations[0].body.statements[0]

    assert isinstance(statement, ReturnStatement)
    assert statement.expression.value == 10


def test_empty_return_statement():
    ast = parse("""
        void main(void) {
            return;
        }
    """)

    statement = ast.declarations[0].body.statements[0]
    assert statement.expression is None


def test_if_else_statement():
    ast = parse("""
        int main(void) {
            if (true) {
                return 1;
            } else {
                return 0;
            }
        }
    """)

    statement = ast.declarations[0].body.statements[0]

    assert isinstance(statement, IfStatement)
    assert statement.else_branch is not None


def test_if_without_else():
    ast = parse("""
        int main(void) {
            if (true) return 1;
            return 0;
        }
    """)

    statement = ast.declarations[0].body.statements[0]

    assert isinstance(statement, IfStatement)
    assert statement.else_branch is None


def test_while_loop():
    ast = parse("""
        int main(void) {
            while (true) {
                break;
            }
            return 0;
        }
    """)

    statement = ast.declarations[0].body.statements[0]
    assert isinstance(statement, WhileStatement)


def test_for_loop():
    ast = parse("""
        int main(void) {
            for (int i = 0; i < 10; i = i + 1) {
                continue;
            }
            return 0;
        }
    """)

    statement = ast.declarations[0].body.statements[0]

    assert isinstance(statement, ForStatement)
    assert statement.initializer is not None
    assert statement.condition is not None
    assert statement.update is not None


def test_for_loop_optional_expressions():
    ast = parse("""
        int main(void) {
            for (;;) {
                break;
            }
            return 0;
        }
    """)

    statement = ast.declarations[0].body.statements[0]

    assert isinstance(statement, ForStatement)
    assert statement.initializer is None
    assert statement.condition is None
    assert statement.update is None


def test_break_and_continue():
    ast = parse("""
        int main(void) {
            while (true) {
                break;
                continue;
            }
            return 0;
        }
    """)

    statements = ast.declarations[0].body.statements[0].body.statements

    assert isinstance(statements[0], BreakStatement)
    assert isinstance(statements[1], ContinueStatement)


def test_operator_precedence():
    ast = parse("""
        int main(void) {
            return 2 + 3 * 4;
        }
    """)

    expression = ast.declarations[0].body.statements[0].expression

    assert isinstance(expression, BinaryExpression)
    assert expression.operator == "+"
    assert isinstance(expression.right, BinaryExpression)
    assert expression.right.operator == "*"


def test_parenthesized_expression():
    ast = parse("""
        int main(void) {
            return (2 + 3) * 4;
        }
    """)

    expression = ast.declarations[0].body.statements[0].expression

    assert expression.operator == "*"
    assert expression.left.operator == "+"


def test_unary_expression():
    ast = parse("""
        int main(void) {
            return -5;
        }
    """)

    expression = ast.declarations[0].body.statements[0].expression

    assert isinstance(expression, UnaryExpression)
    assert expression.operator == "-"


def test_logical_expression():
    ast = parse("""
        int main(void) {
            return true && false || true;
        }
    """)

    expression = ast.declarations[0].body.statements[0].expression

    assert isinstance(expression, BinaryExpression)
    assert expression.operator == "||"
    assert expression.left.operator == "&&"


def test_assignment_expression():
    ast = parse("""
        int main(void) {
            int x;
            x = 10;
            return x;
        }
    """)

    expression = ast.declarations[0].body.statements[1].expression

    assert isinstance(expression, AssignmentExpression)
    assert isinstance(expression.target, VariableExpression)


def test_right_associative_assignment():
    ast = parse("""
        int main(void) {
            int a;
            int b;
            int c;
            a = b = c = 5;
            return a;
        }
    """)

    expression = ast.declarations[0].body.statements[3].expression

    assert isinstance(expression, AssignmentExpression)
    assert isinstance(expression.value, AssignmentExpression)


def test_function_call():
    ast = parse("""
        int main(void) {
            return add(10, 20);
        }
    """)

    expression = ast.declarations[0].body.statements[0].expression

    assert isinstance(expression, CallExpression)
    assert expression.function_name == "add"
    assert len(expression.arguments) == 2


def test_array_access():
    ast = parse("""
        int main(void) {
            int arr[5];
            return arr[2];
        }
    """)

    expression = ast.declarations[0].body.statements[1].expression

    assert isinstance(expression, ArrayAccess)
    assert expression.array_name == "arr"


def test_empty_statement():
    ast = parse("""
        int main(void) {
            ;
            return 0;
        }
    """)

    assert ast.declarations[0].body.statements[0].expression is None


def test_missing_semicolon():
    with pytest.raises(ParserError):
        parse("""
            int main(void) {
                int x = 10
                return x;
            }
        """)


def test_unterminated_block():
    with pytest.raises(ParserError):
        parse("""
            int main(void) {
                return 0;
        """)


def test_invalid_assignment_target():
    with pytest.raises(ParserError):
        parse("""
            int main(void) {
                5 = 10;
                return 0;
            }
        """)


def test_invalid_array_access_target():
    with pytest.raises(ParserError):
        parse("""
            int main(void) {
                int x;
                return (x + 1)[0];
            }
        """)


def test_invalid_function_call_target():
    with pytest.raises(ParserError):
        parse("""
            int main(void) {
                return 5(10);
            }
        """)


def test_unexpected_top_level_token():
    with pytest.raises(ParserError):
        parse("return 10;")


def test_invalid_expression():
    with pytest.raises(ParserError):
        parse("""
        int main(void) {
            return 10 + ;
        }
        """)
