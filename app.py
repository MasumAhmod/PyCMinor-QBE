
from flask import Flask, jsonify, render_template, request
from pathlib import Path
import subprocess

from compiler import compile_source, CompilerError, Compiler
from lexer import tokenize


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024

compiler = Compiler()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/compile", methods=["POST"])
def compile_code():
    data = request.get_json(silent=True) or {}
    source = data.get("source", "")

    if not isinstance(source, str):
        return jsonify({
            "success": False,
            "error": "Source code must be text."
        }), 400

    if not source.strip():
        return jsonify({
            "success": False,
            "error": "Please enter some C Minor code."
        }), 400

    try:
        # Tokenization
        tokens = tokenize(source)

        token_data = [
            {
                "type": token.type,
                "value": token.value,
                "line": token.line,
                "column": token.column
            }
            for token in tokens
        ]

        # Parsing, semantic analysis and code generation
        ast, semantic_result, ir_program, backend_ir = compile_source(
            source,
            "online_input.cminor"
        )

        diagnostics = [
            {
                "code": getattr(item, "code", ""),
                "severity": getattr(item, "severity", "ERROR"),
                "line": getattr(item, "line", 0),
                "column": getattr(item, "column", 0),
                "message": getattr(item, "message", str(item))
            }
            for item in getattr(semantic_result, "diagnostics", [])
        ]

        # Native compilation
        result = compiler.compile(
            source,
            "online_input.cminor"
        )

        if not result.success:
            error = "\n".join(result.diagnostics) or "Compilation failed."

            return jsonify({
                "success": False,
                "error": error,
                "tokens": token_data,
                "ast": str(ast),
                "diagnostics": diagnostics,
                "errors": [error],
                "warnings": [],
                "ir": repr(ir_program),
                "qbe": backend_ir,
                "output": "",
                "exit_code": None
            })

        if not result.executable:
            raise CompilerError("Executable was not generated.")

        # Execute compiled program.
        # LOCAL TESTING ONLY. Do not expose unrestricted execution publicly.
        try:
            execution = subprocess.run(
                [result.executable],
                capture_output=True,
                text=True,
                timeout=3,
                cwd=str(
                    Path(result.executable).resolve().parent
                )
            )

        except subprocess.TimeoutExpired:
            raise CompilerError("Program execution timed out.")

        # Return stdout and exit code separately.
        # A nonzero return code is not automatically a compiler error.
        return jsonify({
            "success": True,
            "tokens": token_data,
            "ast": str(ast),
            "diagnostics": diagnostics,
            "errors": [],
            "warnings": [],
            "ir": repr(ir_program),
            "qbe": backend_ir,
            "output": execution.stdout,
            "exit_code": execution.returncode,
            "runtime_error": execution.stderr
        })

    except CompilerError as error:
        return jsonify({
            "success": False,
            "error": str(error),
            "errors": [str(error)],
            "warnings": [],
            "tokens": [],
            "ast": "",
            "diagnostics": [],
            "ir": "",
            "qbe": "",
            "output": "",
            "exit_code": None
        })

    except Exception as error:
        app.logger.exception("Compiler request failed")

        return jsonify({
            "success": False,
            "error": str(error),
            "errors": [str(error)],
            "warnings": [],
            "tokens": [],
            "ast": "",
            "diagnostics": [],
            "ir": "",
            "qbe": "",
            "output": "",
            "exit_code": None
        }), 500


@app.errorhandler(413)
def request_too_large(error):
    return jsonify({
        "success": False,
        "error": "Source code is too large. Maximum size is 100 KB."
    }), 413


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
