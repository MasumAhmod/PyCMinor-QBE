
from dataclasses import asdict
from flask import Flask, jsonify, render_template, request

from compiler import compile_source
from lexer import tokenize, LexerError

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
        result = compile_source(source, "online_input.cminor")

        token_data = [
            {
                "type": token.type,
                "value": token.value,
                "line": token.line,
                "column": token.column
            }
            for token in result.tokens
        ]

        semantic_result = result.semantic_result

        diagnostics = []
        if semantic_result:
            diagnostics = [
                {
                    "code": item.code,
                    "severity": item.severity,
                    "line": item.line,
                    "column": item.column,
                    "message": item.message
                }
                for item in getattr(
                    semantic_result, "diagnostics", []
                )
            ]

        return jsonify({
            "success": result.success,
            "stage": result.stage,
            "tokens": token_data,
            "ast": str(result.ast) if result.ast else "",
            "diagnostics": diagnostics,
            "errors": result.errors,
            "warnings": result.warnings,
            "ir": result.ir or "",
            "qbe": result.qbe_code or "",
            "executable": result.executable
        })

    except Exception as error:
        app.logger.exception("Compilation failed")
        return jsonify({
            "success": False,
            "error": str(error)
        }), 500


@app.errorhandler(413)
def request_too_large(error):
    return jsonify({
        "success": False,
        "error": "Source code is too large. Maximum size is 100 KB."
    }), 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
