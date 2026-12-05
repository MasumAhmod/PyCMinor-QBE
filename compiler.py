"""
PyCMinor-QBE Compiler
=====================

Complete compilation pipeline:

1. Lexical Analysis
2. Syntax Analysis and AST Generation
3. Semantic Analysis
4. QBE Intermediate Representation Generation
5. QBE Native Code Generation
6. Executable Linking
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Optional

from lexer import tokenize, LexerError, Token
from parser import parse_tokens, ParserError
import semantic as semantic_module
from ir_generator import IRGenerator
from qbe_codegen import QBECodeGenerator


@dataclass
class CompilationResult:
    """Stores the result of a complete compilation operation."""

    success: bool = False
    stage: str = "not_started"
    source_file: str = "main.cminor"

    tokens: List[Token] = field(default_factory=list)
    ast: Optional[Any] = None
    semantic_result: Optional[Any] = None

    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    ir: Optional[str] = None
    qbe_code: Optional[str] = None
    executable: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.success

    def formatted_output(self) -> str:
        lines = [
            "========== PyCMinor-QBE Compiler ==========",
            f"Source: {self.source_file}",
            f"Stage: {self.stage}",
            "",
            (
                "Compilation successful."
                if self.success
                else "Compilation failed."
            )
        ]

        if self.errors:
            lines.append("\nErrors:")
            lines.extend(f"  ERROR: {error}" for error in self.errors)

        if self.warnings:
            lines.append("\nWarnings:")
            lines.extend(f"  WARNING: {warning}" for warning in self.warnings)

        if self.success:
            lines.extend([
                "",
                "Lexical Analysis: SUCCESS",
                "Syntax Analysis: SUCCESS",
                "Semantic Analysis: SUCCESS",
                "IR Generation: SUCCESS",
                "QBE Code Generation: SUCCESS",
                "Executable Generation: SUCCESS"
            ])

            if self.executable:
                lines.append(f"Executable: {self.executable}")

        return "\n".join(lines)


class Compiler:
    """Main controller for the PyCMinor compiler."""

    def __init__(self, output_directory: Optional[str] = None):
        self.last_result: Optional[CompilationResult] = None
        self.output_directory = (
            Path(output_directory)
            if output_directory
            else Path.cwd() / "output"
        )

    def _finish(self, result: CompilationResult) -> CompilationResult:
        self.last_result = result
        return result

    def compile(
        self,
        source_code: str,
        source_file: str = "main.cminor"
    ) -> CompilationResult:
        result = CompilationResult(source_file=source_file)

        if not isinstance(source_code, str):
            result.stage = "validation"
            result.errors.append("Source code must be a string.")
            return self._finish(result)

        if not source_code.strip():
            result.stage = "validation"
            result.errors.append("Source code is empty.")
            return self._finish(result)

        # 1. Lexical analysis
        result.stage = "lexical_analysis"
        try:
            result.tokens = tokenize(source_code)
        except LexerError as error:
            result.errors.append(str(error))
            return self._finish(result)
        except Exception as error:
            result.errors.append(
                f"Unexpected lexical analysis error: {error}"
            )
            return self._finish(result)

        # 2. Syntax analysis and AST generation
        result.stage = "syntax_analysis"
        try:
            result.ast = parse_tokens(result.tokens)
        except ParserError as error:
            result.errors.append(str(error))
            return self._finish(result)
        except Exception as error:
            result.errors.append(
                f"Unexpected syntax analysis error: {error}"
            )
            return self._finish(result)

        # 3. Semantic analysis
        result.stage = "semantic_analysis"
        try:
            analyzer_class = getattr(
                semantic_module, "SemanticAnalyzer", None
            )
            if analyzer_class is None:
                raise ImportError(
                    "SemanticAnalyzer was not found in semantic.py."
                )

            analyzer = analyzer_class(file_path=source_file)
            semantic_result = analyzer.analyze(result.ast)

            if semantic_result is None:
                result.errors.append(
                    "Semantic analyzer returned no result."
                )
                return self._finish(result)

            result.semantic_result = semantic_result

            for diagnostic in getattr(
                semantic_result, "diagnostics", []
            ):
                message = (
                    f"{getattr(diagnostic, 'file', source_file)}:"
                    f"{getattr(diagnostic, 'line', 0)}:"
                    f"{getattr(diagnostic, 'column', 0)}: "
                    f"{getattr(diagnostic, 'code', 'SEMANTIC')}: "
                    f"{getattr(diagnostic, 'message', diagnostic)}"
                )
                severity = str(
                    getattr(diagnostic, "severity", "")
                ).lower()

                if "error" in severity:
                    result.errors.append(message)
                elif "warning" in severity:
                    result.warnings.append(message)

            if not getattr(semantic_result, "ok", False) or result.errors:
                if not result.errors:
                    result.errors.append(
                        "Semantic analysis did not report success."
                    )
                return self._finish(result)

        except Exception as error:
            result.errors.append(
                f"Unexpected semantic analysis error: {error}"
            )
            return self._finish(result)

        # 4. Generate QBE intermediate representation
        result.stage = "ir_generation"
        try:
            generator = IRGenerator()
            generated_ir = generator.generate(result.ast)

            if not isinstance(generated_ir, str) or not generated_ir.strip():
                raise RuntimeError(
                    "IR generator returned empty or invalid output."
                )

            result.ir = generated_ir
        except Exception as error:
            result.errors.append(
                f"IR generation failed: {error}"
            )
            return self._finish(result)

        # 5-6. Generate native executable using QBE and GCC
        result.stage = "native_executable_generation"
        try:
            self.output_directory.mkdir(parents=True, exist_ok=True)

            source_stem = Path(source_file).stem or "main"
            executable_path = (
                self.output_directory / f"{source_stem}.exe"
            )

            # Remove a previous build so a failed build cannot leave a
            # stale executable that might be mistaken for this build.
            if executable_path.exists():
                executable_path.unlink()

            backend = QBECodeGenerator()
            generated_executable = backend.generate(
                result.ir,
                str(executable_path)
            )

            executable_path = Path(generated_executable)
            if not executable_path.is_file():
                raise RuntimeError(
                    "Backend reported success, but the executable "
                    f"was not found: {executable_path}"
                )

            result.executable = str(executable_path.resolve())

            assembly_path = executable_path.with_suffix(".s")
            if assembly_path.is_file():
                result.qbe_code = assembly_path.read_text(
                    encoding="utf-8",
                    errors="replace"
                )

        except Exception as error:
            result.errors.append(
                f"Native executable generation failed: {error}"
            )
            return self._finish(result)

        result.success = True
        result.stage = "completed"
        return self._finish(result)

    def compile_file(self, file_path: str) -> CompilationResult:
        path = Path(file_path)

        try:
            source_code = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            result = CompilationResult(
                source_file=str(path),
                stage="file_loading"
            )
            result.errors.append(
                f"Unable to read source file: {error}"
            )
            return self._finish(result)

        return self.compile(source_code, str(path))


def compile_source(
    source_code: str,
    source_file: str = "main.cminor"
) -> CompilationResult:
    return Compiler().compile(source_code, source_file)


def compile_file(file_path: str) -> CompilationResult:
    return Compiler().compile_file(file_path)


def main() -> int:
    import argparse

    argument_parser = argparse.ArgumentParser(
        description="PyCMinor-QBE Compiler"
    )
    argument_parser.add_argument(
        "file",
        help="Path to the C Minor source file"
    )
    args = argument_parser.parse_args()

    result = Compiler().compile_file(args.file)
    print(result.formatted_output())

    if result.success:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
