
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class IRInstruction:
    op: str
    dst: Optional[str] = None
    a: Optional[str] = None
    b: Optional[str] = None
    extra: Optional[str] = None
    source_line: int = 0


@dataclass
class IRFunction:
    name: str
    return_type: str
    params: List[str]
    instructions: List[IRInstruction] = field(default_factory=list)


@dataclass
class IRProgram:
    functions: List[IRFunction] = field(default_factory=list)
    strings: dict = field(default_factory=dict)


def dump_ir(ir_program: IRProgram):
    print("--- Student IR Dump ---")

    for key, value in ir_program.strings.items():
        print(f"{key} = STRING {value!r}")

    for fn in ir_program.functions:
        print(f"function {fn.return_type} ${fn.name}({', '.join(fn.params)}):")

        for instr in fn.instructions:
            if instr.op == "LABEL":
                print(f"  {instr.a}:")
            else:
                dst = f"{instr.dst} = " if instr.dst else ""
                args = [
                    item for item in
                    (instr.a, instr.b, instr.extra)
                    if item is not None
                ]
                print(f"    {dst}{instr.op} {', '.join(args)}")
