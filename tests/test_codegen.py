
import pytest

from ir import IRInstruction, IRFunction, IRProgram
from qbe_codegen import (
    QBECodegenError,
    QBECodeGenerator,
    generate_qbe,
    write_qbe,
)


def make_program(instructions, return_type="int", name="main", params=None):
    function = IRFunction(
        name=name,
        return_type=return_type,
        params=params or [],
        instructions=instructions,
    )
    return IRProgram(functions=[function])


def test_generate_empty_program():
    assert generate_qbe(IRProgram()).strip() == ""


def test_generate_main_function():
    program = make_program([
        IRInstruction("RET", a="0")
    ])

    output = generate_qbe(program)

    assert "export function w $main()" in output
    assert "ret 0" in output


def test_generate_void_function():
    program = make_program(
        [IRInstruction("RET")],
        return_type="void",
        name="helper",
    )

    output = generate_qbe(program)

    assert "function $helper()" in output
    assert "ret" in output


def test_generate_function_parameters():
    program = make_program(
        [IRInstruction("RET", a="0")],
        params=["x", "y"],
    )

    output = generate_qbe(program)

    assert "w %v_x, w %v_y" in output


def test_name_preserves_temporary():
    assert QBECodeGenerator.name("%t1") == "%t1"


def test_name_sanitizes_identifier():
    assert QBECodeGenerator.name("my-var") == "%v_my_var"


def test_name_handles_leading_digit():
    assert QBECodeGenerator.name("2value") == "%v_v_2value"


def test_value_handles_none_and_integer():
    assert QBECodeGenerator.value(None) == "0"
    assert QBECodeGenerator.value("123") == "123"
    assert QBECodeGenerator.value("-5") == "-5"


def test_value_converts_identifier():
    assert QBECodeGenerator.value("answer") == "%v_answer"


@pytest.mark.parametrize(
    ("op", "expected"),
    [
        ("ADD", "add"),
        ("SUB", "sub"),
        ("MUL", "mul"),
        ("DIV", "div"),
        ("MOD", "rem"),
    ],
)
def test_arithmetic_operations(op, expected):
    program = make_program([
        IRInstruction(op, dst="%t1", a="10", b="2"),
        IRInstruction("RET", a="%t1"),
    ])

    output = generate_qbe(program)

    assert f"%t1 =w {expected} 10, 2" in output


@pytest.mark.parametrize(
    ("op", "expected"),
    [
        ("EQ", "ceqw"),
        ("NE", "cnew"),
        ("LT", "csltw"),
        ("GT", "csgtw"),
        ("LE", "cslew"),
        ("GE", "csgew"),
    ],
)
def test_comparison_operations(op, expected):
    program = make_program([
        IRInstruction(op, dst="%t1", a="3", b="4"),
        IRInstruction("RET", a="%t1"),
    ])

    output = generate_qbe(program)

    assert f"%t1 =w {expected} 3, 4" in output


@pytest.mark.parametrize(
    ("op", "expected"),
    [
        ("MOV", "copy"),
        ("NEG", "neg"),
        ("NOT", "ceqw"),
        ("AND", "and"),
        ("OR", "or"),
    ],
)
def test_unary_and_logical_operations(op, expected):
    program = make_program([
        IRInstruction(op, dst="%t1", a="5", b="1"),
        IRInstruction("RET", a="%t1"),
    ])

    output = generate_qbe(program)

    assert f"%t1 =w {expected}" in output


def test_store_operation():
    program = make_program([
        IRInstruction("STORE", dst="result", a="42"),
        IRInstruction("RET", a="0"),
    ])

    output = generate_qbe(program)

    assert "%v_result =w copy 42" in output


def test_label_and_jump():
    program = make_program([
        IRInstruction("JMP", a="end"),
        IRInstruction("LABEL", a="end"),
        IRInstruction("RET", a="0"),
    ])

    output = generate_qbe(program)

    assert "jmp @end" in output
    assert "@end" in output


def test_conditional_jump():
    program = make_program([
        IRInstruction("JZ", a="%t1", b="false_label"),
        IRInstruction("LABEL", a="false_label"),
        IRInstruction("RET", a="0"),
    ])

    output = generate_qbe(program)

    assert "jnz %t1, @ir_cont_1, @false_label" in output
    assert "@ir_cont_1" in output


def test_return_with_value():
    program = make_program([
        IRInstruction("RET", a="7")
    ])

    assert "ret 7" in generate_qbe(program)


def test_return_without_value():
    program = make_program(
        [IRInstruction("RET")],
        return_type="void",
    )

    assert "ret\n" in generate_qbe(program)


def test_call_with_arguments():
    program = make_program([
        IRInstruction("CALL", dst="%t1", a="sum", extra="2, 3"),
        IRInstruction("RET", a="%t1"),
    ])

    output = generate_qbe(program)

    assert "%t1 =w call $sum(w 2, w 3)" in output


def test_call_without_destination():
    program = make_program([
        IRInstruction("CALL", a="print", extra="42"),
        IRInstruction("RET", a="0"),
    ])

    output = generate_qbe(program)

    assert "call $print(w 42)" in output


def test_call_without_arguments():
    program = make_program([
        IRInstruction("CALL", dst="%t1", a="get_value"),
        IRInstruction("RET", a="%t1"),
    ])

    output = generate_qbe(program)

    assert "%t1 =w call $get_value()" in output


def test_unsupported_return_type():
    program = make_program(
        [IRInstruction("RET", a="0")],
        return_type="string",
    )

    with pytest.raises(QBECodegenError):
        generate_qbe(program)


def test_unsupported_instruction():
    program = make_program([
        IRInstruction("UNKNOWN_OP", dst="%t1"),
    ])

    with pytest.raises(QBECodegenError):
        generate_qbe(program)


def test_unreachable_instructions_are_skipped():
    program = make_program([
        IRInstruction("JMP", a="end"),
        IRInstruction("ADD", dst="%t1", a="1", b="2"),
        IRInstruction("LABEL", a="end"),
        IRInstruction("RET", a="0"),
    ])

    output = generate_qbe(program)

    assert "%t1 =w add 1, 2" not in output
    assert "jmp @end" in output


def test_write_qbe_creates_file(tmp_path):
    program = make_program([
        IRInstruction("RET", a="0")
    ])

    output_path = tmp_path / "output.ssa"

    result = write_qbe(program, str(output_path))

    assert result == str(output_path)
    assert output_path.exists()
    assert "export function w $main()" in output_path.read_text(
        encoding="utf-8"
    )


def test_generator_resets_between_generations():
    generator = QBECodeGenerator()

    program = make_program([
        IRInstruction("JZ", a="1", b="end"),
        IRInstruction("LABEL", a="end"),
        IRInstruction("RET", a="0"),
    ])

    first = generator.generate(program)
    second = generator.generate(program)

    assert first == second
    assert "@ir_cont_1" in second
