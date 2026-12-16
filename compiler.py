
from dataclasses import dataclass, field
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

from parser import parse
from semantic import analyze
from ir_generator import generate_ir
from qbe_codegen import generate_qbe


class CompilerError(Exception):
    pass


@dataclass
class CompilationResult:
    success: bool
    stage: str
    ir: str = ""
    executable: str | None = None
    diagnostics: list[str] = field(default_factory=list)
    output: str = ""


def find_qbe():
    qbe = shutil.which("qbe")
    if qbe:
        return qbe

    for candidate in (
        Path.home() / "qbe" / "qbe.exe",
        Path.home() / "qbe" / "qbe"
    ):
        if candidate.is_file():
            return str(candidate)

    raise CompilerError("QBE backend not found. Add QBE to PATH.")


def find_gcc():
    gcc = shutil.which("gcc")
    if gcc:
        return gcc

    raise CompilerError("GCC not found. Add GCC to PATH.")


def get_qbe_target():
    if platform.system() == "Windows":
        return "amd64_win"
    if platform.system() in ("Linux", "Darwin"):
        return "amd64_sysv"

    raise CompilerError(f"Unsupported operating system: {platform.system()}")


def compile_source(source, filename="input.cm"):
    try:
        ast = parse(source)
    except Exception as exc:
        raise CompilerError(f"Parsing failed: {exc}") from exc

    semantic_result = analyze(ast, filename)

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
        raise CompilerError(f"Code generation failed: {exc}") from exc

    return ast, semantic_result, ir_program, backend_ir


class Compiler:
    def compile(self, source=None, filename="program.cminor", **kwargs):
        if "source_code" in kwargs:
            source = kwargs.pop("source_code")

        if "source_file" in kwargs:
            filename = kwargs.pop("source_file")

        if kwargs:
            return CompilationResult(
                False, "input",
                diagnostics=[f"Unexpected arguments: {', '.join(kwargs)}"]
            )

        if not isinstance(source, str):
            return CompilationResult(False, "input", diagnostics=["No source code provided."])

        stage = "compilation"
        backend_ir = ""

        try:
            _, _, _, backend_ir = compile_source(source, filename)

            qbe = find_qbe()
            gcc = find_gcc()

            with tempfile.TemporaryDirectory(prefix="pycminor_") as temp:
                folder = Path(temp)
                il_path = folder / "program.ssa"
                asm_path = folder / "program.s"
                executable_path = folder / (
                    "program.exe" if platform.system() == "Windows" else "program"
                )

                il_path.write_text(backend_ir, encoding="utf-8")

                stage = "QBE"
                qbe_result = subprocess.run(
                    [qbe, "-t", get_qbe_target(), "-o", str(asm_path), str(il_path)],
                    capture_output=True, text=True, timeout=20
                )

                if qbe_result.returncode != 0:
                    raise CompilerError(qbe_result.stderr or "QBE failed.")

                stage = "GCC"
                gcc_result = subprocess.run(
                    [gcc, str(asm_path), "-o", str(executable_path)],
                    capture_output=True, text=True, timeout=20
                )

                if gcc_result.returncode != 0:
                    raise CompilerError(gcc_result.stderr or "GCC linking failed.")

                # This copy is temporary because the TemporaryDirectory will be removed.
                persistent_dir = Path("build")
                persistent_dir.mkdir(exist_ok=True)

                final_executable = persistent_dir / executable_path.name
                shutil.copy2(executable_path, final_executable)

            return CompilationResult(
                True, "complete", backend_ir,
                str(final_executable.resolve()), []
            )

        except subprocess.TimeoutExpired:
            return CompilationResult(
                False, stage, backend_ir,
                diagnostics=[f"{stage} stage timed out."]
            )

        except Exception as exc:
            return CompilationResult(
                False, stage, backend_ir,
                diagnostics=[str(exc)]
            )

    def compile_file(self, source_path, output_path=None):
        source_path = Path(source_path)

        if not source_path.is_file():
            return CompilationResult(
                False, "input",
                diagnostics=[f"Source file not found: {source_path}"]
            )

        try:
            source = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            return CompilationResult(False, "input", diagnostics=[str(exc)])

        result = self.compile(source, source_path.name)

        if not result.success or output_path is None:
            return result

        if result.executable is None:
            return CompilationResult(
                False, "output",
                diagnostics=["Executable path is missing."]
            )

        try:
            destination = Path(output_path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(result.executable, destination)
            result.executable = str(destination.resolve())
        except OSError as exc:
            return CompilationResult(False, "output", diagnostics=[str(exc)])

        return result
