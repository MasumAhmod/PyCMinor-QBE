
from dataclasses import dataclass, field
from pathlib import Path
import shutil
import subprocess

from parser import parse
from semantic import analyze
from ir_generator import generate_ir
from qbe_codegen import generate_qbe


class CompilerError(Exception):
    """Raised when compilation fails."""


@dataclass
class CompilationResult:
    success: bool
    stage: str
    ir: str = ""
    executable: str | None = None
    diagnostics: list[str] = field(default_factory=list)

    def formatted_output(self) -> str:
        if self.success:
            return "Compilation successful."
        return "\n".join(self.diagnostics) or "Compilation failed."


def find_qbe() -> str:
    qbe = shutil.which("qbe")
    if qbe:
        return qbe

    home = Path.home()
    for candidate in (
        home / "qbe" / "qbe.exe",
        home / "qbe" / "qbe",
    ):
        if candidate.is_file():
            return str(candidate)

    raise CompilerError("QBE backend not found. Add QBE to PATH.")


def find_gcc() -> str:
    gcc = shutil.which("gcc")
    if not gcc:
        raise CompilerError("GCC not found. Add GCC to PATH.")
    return gcc


def compile_source(source, filename="input.cm"):
    """Run frontend, semantic analysis, IR and QBE generation."""

    try:
        ast = parse(source)
    except Exception as exc:
        raise CompilerError(f"Parsing failed: {exc}") from exc

    try:
        semantic_result = analyze(ast, filename)
    except Exception as exc:
        raise CompilerError(
            f"Semantic analysis failed: {exc}"
        ) from exc

    if not semantic_result.ok:
        messages = [
            f"{d.code}: {d.message}"
            for d in semantic_result.diagnostics
        ]
        raise CompilerError("\n".join(messages))

    try:
        ir_program = generate_ir(ast, semantic_result)
        backend_ir = generate_qbe(ir_program)
    except Exception as exc:
        raise CompilerError(
            f"Code generation failed: {exc}"
        ) from exc

    return ast, semantic_result, ir_program, backend_ir


class Compiler:
    """Compiler interface for GUI and CLI."""

    def __init__(self, output_dir="build"):
        self.output_dir = Path(output_dir)

    def compile(
        self,
        source=None,
        filename="program.cminor",
        source_code=None,
        source_file=None,
        **kwargs
    ) -> CompilationResult:

        stage = "parsing"
        backend_ir = ""

        try:
            if source_code is not None:
                source = source_code

            if source_file is not None:
                filename = source_file

            if "filename" in kwargs:
                filename = kwargs.pop("filename")

            if kwargs:
                raise TypeError(
                    f"Unexpected arguments: {', '.join(kwargs)}"
                )

            if source is None:
                raise CompilerError("No source code provided.")

            _, _, _, backend_ir = compile_source(
                source,
                str(filename)
            )

            qbe = find_qbe()
            gcc = find_gcc()

            self.output_dir.mkdir(
                parents=True,
                exist_ok=True
            )

            stem = Path(filename).stem or "program"

            il_path = self.output_dir / f"{stem}.ssa"
            asm_path = self.output_dir / f"{stem}.s"

            if shutil.which("gcc") and Path(gcc).name.lower().startswith("gcc"):
                exe_path = self.output_dir / f"{stem}.exe"
            else:
                exe_path = self.output_dir / f"{stem}.exe"

            il_path.write_text(
                backend_ir,
                encoding="utf-8"
            )

            stage = "qbe"

            qbe_result = subprocess.run(
                [
                    qbe,
                    "-t",
                    "amd64_win",
                    "-o",
                    str(asm_path),
                    str(il_path)
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False
            )

            if qbe_result.returncode != 0:
                raise CompilerError(
                    "QBE code generation failed:\n"
                    + (
                        qbe_result.stderr.strip()
                        or qbe_result.stdout.strip()
                    )
                )

            if not asm_path.is_file():
                raise CompilerError(
                    "QBE did not produce assembly output."
                )

            stage = "gcc"

            gcc_result = subprocess.run(
                [
                    gcc,
                    str(asm_path),
                    "-o",
                    str(exe_path)
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False
            )

            if gcc_result.returncode != 0:
                raise CompilerError(
                    "GCC linking failed:\n"
                    + (
                        gcc_result.stderr.strip()
                        or gcc_result.stdout.strip()
                    )
                )

            if not exe_path.is_file():
                raise CompilerError(
                    "Executable was not created."
                )

            return CompilationResult(
                success=True,
                stage="complete",
                ir=backend_ir,
                executable=str(exe_path.resolve()),
                diagnostics=[]
            )

        except subprocess.TimeoutExpired as exc:
            message = f"{stage} stage timed out."
        except Exception as exc:
            message = str(exc)

        return CompilationResult(
            success=False,
            stage=stage,
            ir=backend_ir,
            executable=None,
            diagnostics=[message]
        )

    def compile_file(
        self,
        source_path,
        output_path=None
    ) -> CompilationResult:

        source_path = Path(source_path)

        if not source_path.is_file():
            return CompilationResult(
                success=False,
                stage="input",
                diagnostics=[
                    f"Source file not found: {source_path}"
                ]
            )

        try:
            source = source_path.read_text(
                encoding="utf-8"
            )
        except (OSError, UnicodeError) as exc:
            return CompilationResult(
                success=False,
                stage="input",
                diagnostics=[str(exc)]
            )

        result = self.compile(
            source_code=source,
            source_file=source_path.name
        )

        if not result.success or output_path is None:
            return result

        try:
            destination = Path(output_path)
            destination.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            shutil.copy2(
                result.executable,
                destination
            )

            result.executable = str(
                destination.resolve()
            )

        except OSError as exc:
            return CompilationResult(
                success=False,
                stage="output",
                ir=result.ir,
                diagnostics=[str(exc)]
            )

        return result
