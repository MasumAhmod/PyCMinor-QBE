"""
qbe_codegen.py

Compiles QBE Intermediate Language into a Windows executable.

Pipeline:
    QBE IL (.ssa)
        |
        v
    QBE compiler
        |
        v
    Windows x64 Assembly (.s)
        |
        v
    UCRT64 GCC
        |
        v
    Windows executable (.exe)

Tested toolchain:
    QBE 1.3
    Target: amd64_win
    GCC: MSYS2 UCRT64
"""

import os
import shutil
import subprocess

from pathlib import Path
from typing import Optional, Union


class QBECodegenError(Exception):
    """Raised when QBE or GCC compilation fails."""


class QBECodeGenerator:

    def __init__(
        self,
        qbe_path: Optional[Union[str, Path]] = None,
        compiler_path: Optional[Union[str, Path]] = None,
        target: str = "amd64_win",
    ):
        self.qbe_path = self._resolve_executable(
            qbe_path,
            "QBE_PATH",
            "qbe",
            [
                Path.home() / "Downloads" / "qbe-1.3" / "qbe.exe",
                Path.home() / "Downloads" / "qbe-1.3" / "qbe",
            ],
        )

        self.compiler_path = self._resolve_executable(
            compiler_path,
            "CC",
            "gcc",
            [
                Path("C:/msys64/ucrt64/bin/gcc.exe"),
            ],
        )

        self.target = target

        if not self.qbe_path:
            raise QBECodegenError(
                "QBE executable was not found.\n"
                "Set QBE_PATH or provide qbe_path when creating "
                "QBECodeGenerator."
            )

        if not self.compiler_path:
            raise QBECodegenError(
                "GCC executable was not found.\n"
                "Set CC or provide compiler_path when creating "
                "QBECodeGenerator."
            )

    # ---------------------------------------------------------
    # Executable discovery
    # ---------------------------------------------------------

    @staticmethod
    def _resolve_executable(
        explicit_path,
        environment_variable,
        executable_name,
        candidates,
    ) -> Optional[str]:

        # Explicit path has highest priority.
        if explicit_path:
            path = Path(explicit_path).expanduser()

            if path.is_file():
                return str(path.resolve())

            raise QBECodegenError(
                f"Executable does not exist: {path}"
            )

        # Environment variable.
        environment_path = os.environ.get(environment_variable)

        if environment_path:
            path = Path(environment_path).expanduser()

            if path.is_file():
                return str(path.resolve())

        # Search PATH.
        found = shutil.which(executable_name)

        if found:
            return str(Path(found).resolve())

        # Search known installation locations.
        for candidate in candidates:
            candidate = Path(candidate).expanduser()

            if candidate.is_file():
                return str(candidate.resolve())

        return None

    # ---------------------------------------------------------
    # Main compilation method
    # ---------------------------------------------------------

    def generate(
        self,
        qbe_ir: str,
        output_path: Union[str, Path],
    ) -> Path:
        """
        Compile QBE IL into a Windows executable.

        Args:
            qbe_ir:
                Generated QBE Intermediate Language.

            output_path:
                Destination executable path, e.g. program.exe.

        Returns:
            Path to the generated executable.
        """

        if not isinstance(qbe_ir, str) or not qbe_ir.strip():
            raise QBECodegenError(
                "QBE IL input is empty."
            )

        executable_path = Path(output_path).expanduser()

        if executable_path.suffix.lower() != ".exe":
            executable_path = executable_path.with_suffix(".exe")

        executable_path = executable_path.resolve()

        executable_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        # Intermediate files are saved beside the executable.
        base_name = executable_path.stem

        ir_path = executable_path.parent / f"{base_name}.ssa"
        assembly_path = executable_path.parent / f"{base_name}.s"

        # Save QBE IL.
        try:
            ir_path.write_text(
                qbe_ir,
                encoding="utf-8",
            )
        except OSError as error:
            raise QBECodegenError(
                f"Could not write QBE IL file:\n{error}"
            ) from error

        # -----------------------------------------------------
        # Stage 1: QBE IL -> Windows x64 assembly
        # -----------------------------------------------------

        qbe_command = [
            self.qbe_path,
            "-t",
            self.target,
            "-o",
            str(assembly_path),
            str(ir_path),
        ]

        try:
            qbe_result = subprocess.run(
                qbe_command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=str(executable_path.parent),
                check=False,
            )

        except OSError as error:
            raise QBECodegenError(
                f"Could not execute QBE:\n{error}"
            ) from error

        if qbe_result.returncode != 0:
            raise QBECodegenError(
                "QBE compilation failed.\n\n"
                f"Command: {' '.join(qbe_command)}\n\n"
                f"Exit code: {qbe_result.returncode}\n\n"
                f"Output:\n{qbe_result.stdout}\n"
                f"Errors:\n{qbe_result.stderr}"
            )

        if not assembly_path.is_file():
            raise QBECodegenError(
                "QBE did not generate the expected assembly file:\n"
                f"{assembly_path}"
            )

        # -----------------------------------------------------
        # Stage 2: Assembly -> Windows executable
        # -----------------------------------------------------

        gcc_command = [
            self.compiler_path,
            str(assembly_path),
            "-o",
            str(executable_path),
        ]

        try:
            gcc_result = subprocess.run(
                gcc_command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                cwd=str(executable_path.parent),
                check=False,
            )

        except OSError as error:
            raise QBECodegenError(
                f"Could not execute GCC:\n{error}"
            ) from error

        if gcc_result.returncode != 0:
            raise QBECodegenError(
                "GCC linking failed.\n\n"
                f"Command: {' '.join(gcc_command)}\n\n"
                f"Exit code: {gcc_result.returncode}\n\n"
                f"Output:\n{gcc_result.stdout}\n"
                f"Errors:\n{gcc_result.stderr}"
            )

        if not executable_path.is_file():
            raise QBECodegenError(
                "GCC finished without producing the expected executable:\n"
                f"{executable_path}"
            )

        return executable_path

    # ---------------------------------------------------------
    # Alternative API
    # ---------------------------------------------------------

    def compile(
        self,
        qbe_ir: str,
        output_path: Union[str, Path],
    ) -> Path:
        """Alias for generate()."""

        return self.generate(
            qbe_ir,
            output_path,
        )


def generate_executable(
    qbe_ir: str,
    output_path: Union[str, Path],
    qbe_path: Optional[Union[str, Path]] = None,
    compiler_path: Optional[Union[str, Path]] = None,
) -> Path:
    """Convenience function for generating a Windows executable."""

    generator = QBECodeGenerator(
        qbe_path=qbe_path,
        compiler_path=compiler_path,
    )

    return generator.generate(
        qbe_ir,
        output_path,
    )


if __name__ == "__main__":

    sample_ir = """
export function w $main() {
@start
    ret 42
}
"""

    try:
        generator = QBECodeGenerator()

        executable = generator.generate(
            sample_ir,
            "output/test.exe",
        )

        print("Compilation successful!")
        print(f"Executable: {executable}")

    except QBECodegenError as error:
        print("Compilation failed:")
        print(error)