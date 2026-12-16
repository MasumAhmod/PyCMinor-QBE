
from dataclasses import dataclass, field
from pathlib import Path
import platform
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
    """Find the QBE executable."""

    qbe = shutil.which("qbe")

    if qbe:
        return qbe

    home = Path.home()

    candidates = [
        home / "qbe" / "qbe.exe",
        home / "qbe" / "qbe",
    ]

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    raise CompilerError(
        "QBE backend not found. Add QBE to PATH."
    )


def find_gcc() -> str:
    """Find the GCC compiler."""

    gcc = shutil.which("gcc")

    if gcc:
        return gcc

    raise CompilerError(
        "GCC not found. Add GCC to PATH."
    )


def get_qbe_target() -> str:
    """Return the appropriate QBE target for the operating system."""

    system = platform.system()

    if system == "Windows":
        return "amd64_win"

    if system == "Linux":
        return "amd64_sysv"

    if system == "Darwin":
        return "amd64_sysv"

    raise CompilerError(
        f"Unsupported operating system: {system}"
    )


def get_executable_name(stem: str) -> str:
    """Generate an executable filename for the current OS."""

    if platform.system() == "Windows":
        return f"{stem}.exe"

    return stem


def compile_source(source, filename="input.cm"):
    """
    Run the compiler frontend and generate QBE IL.

    Returns:
        ast,
        semantic_result,
        ir_program,
        backend_ir
    """

    try:
        ast = parse(source)

    except Exception as exc:
        raise CompilerError(
            f"Parsing failed: {exc}"
        ) from exc

    try:
        semantic_result = analyze(ast, filename)

    except Exception as exc:
        raise CompilerError(
            f"Semantic analysis failed: {exc}"
        ) from exc

    if not semantic_result.ok:
        messages = [
            f"{diagnostic.code}: {diagnostic.message}"
            for diagnostic in semantic_result.diagnostics
        ]

        raise CompilerError("\n".join(messages))

    try:
        ir_program = generate_ir(
            ast,
            semantic_result
        )

        backend_ir = generate_qbe(ir_program)

    except Exception as exc:
        raise CompilerError(
            f"Code generation failed: {exc}"
        ) from exc

    return (
        ast,
        semantic_result,
        ir_program,
        backend_ir
    )


class Compiler:
    """Compiler interface for CLI, GUI, and Flask applications."""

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
            # Support alternative argument names.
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
                raise CompilerError(
                    "No source code provided."
                )

            # Frontend and QBE IL generation.
            _, _, _, backend_ir = compile_source(
                source,
                str(filename)
            )

            # Locate external tools.
            stage = "tool detection"

            qbe = find_qbe()
            gcc = find_gcc()
            target = get_qbe_target()

            # Create output directory.
            self.output_dir.mkdir(
                parents=True,
                exist_ok=True
            )

            stem = Path(filename).stem or "program"

            il_path = self.output_dir / f"{stem}.ssa"
            asm_path = self.output_dir / f"{stem}.s"

            executable_name = get_executable_name(stem)
            executable_path = self.output_dir / executable_name

            # Save QBE intermediate language.
            il_path.write_text(
                backend_ir,
                encoding="utf-8"
            )

            # Generate assembly using QBE.
            stage = "qbe"

            qbe_result = subprocess.run(
                [
                    qbe,
                    "-t",
                    target,
                    "-o",
                    str(asm_path),
                    str(il_path)
                ],
                capture_output=True,
                text=True,
                timeout=20,
                check=False
            )

            if qbe_result.returncode != 0:
                error = (
                    qbe_result.stderr.strip()
                    or qbe_result.stdout.strip()
                    or "Unknown QBE error."
                )

                raise CompilerError(
                    f"QBE code generation failed:\n{error}"
                )

            if not asm_path.is_file():
                raise CompilerError(
                    "QBE did not produce assembly output."
                )

            # Generate native executable using GCC.
            stage = "gcc"

            gcc_result = subprocess.run(
                [
                    gcc,
                    str(asm_path),
                    "-o",
                    str(executable_path)
                ],
                capture_output=True,
                text=True,
                timeout=20,
                check=False
            )

            if gcc_result.returncode != 0:
                error = (
                    gcc_result.stderr.strip()
                    or gcc_result.stdout.strip()
                    or "Unknown GCC error."
                )

                raise CompilerError(
                    f"GCC linking failed:\n{error}"
                )

            if not executable_path.is_file():
                raise CompilerError(
                    "GCC did not produce an executable."
                )

            return CompilationResult(
                success=True,
                stage="complete",
                ir=backend_ir,
                executable=str(
                    executable_path.resolve()
                ),
                diagnostics=[]
            )

        except subprocess.TimeoutExpired:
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

        # Check source file.
        if not source_path.is_file():
            return CompilationResult(
                success=False,
                stage="input",
                diagnostics=[
                    f"Source file not found: {source_path}"
                ]
            )

        # Read source code.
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

        # Compile source code.
        result = self.compile(
            source_code=source,
            source_file=source_path.name
        )

        if not result.success or output_path is None:
            return result

        # Copy generated executable to requested destination.
        try:
            if result.executable is None:
                return CompilationResult(
                    success=False,
                    stage="output",
                    ir=result.ir,
                    diagnostics=[
                        "Compilation succeeded but executable path is missing."
                    ]
                )

            source_executable = Path(result.executable)

            if not source_executable.is_file():
                return CompilationResult(
                    success=False,
                    stage="output",
                    ir=result.ir,
                    diagnostics=[
                        f"Executable not found: {source_executable}"
                    ]
                )

            destination = Path(output_path)

            destination.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            shutil.copy2(
                source_executable,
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
