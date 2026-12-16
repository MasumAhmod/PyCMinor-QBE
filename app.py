
from flask import Flask, jsonify, render_template, request

from compiler import compile_source, CompilerError
from lexer import tokenize

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024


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
        # Lexical Analysis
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

        # Compilation pipeline
        ast, semantic_result, ir_program, backend_ir = (
            compile_source(source, "online_input.cminor")
        )

        # Semantic diagnostics
        diagnostics = []

        if semantic_result:
            diagnostics = [
                {
                    "code": getattr(item, "code", ""),
                    "severity": getattr(item, "severity", "ERROR"),
                    "line": getattr(item, "line", 0),
                    "column": getattr(item, "column", 0),
                    "message": getattr(item, "message", str(item))
                }
                for item in getattr(
                    semantic_result, "diagnostics", []
                )
            ]

        # Student IR representation
        student_ir = repr(ir_program)

        return jsonify({
            "success": True,
            "stage": "completed",
            "tokens": token_data,
            "ast": str(ast),
            "diagnostics": diagnostics,
            "errors": [],
            "warnings": [],
            "ir": student_ir,
            "qbe": backend_ir,
            "executable": None
        })

    except CompilerError as error:
        return jsonify({
            "success": False,
            "stage": "compilation",
            "error": str(error),
            "errors": [str(error)],
            "warnings": [],
            "tokens": [],
            "ast": "",
            "diagnostics": [],
            "ir": "",
            "qbe": "",
            "executable": None
        })

    except Exception as error:
        app.logger.exception("Compilation failed")

        return jsonify({
            "success": False,
            "stage": "server",
            "error": str(error),
            "errors": [str(error)],
            "warnings": [],
            "tokens": [],
            "ast": "",
            "diagnostics": [],
            "ir": "",
            "qbe": "",
            "executable": None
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
