
document.addEventListener("DOMContentLoaded", () => {
    const editor = document.getElementById("codeEditor");
    const compileButton = document.getElementById("compileButton");
    const clearButton = document.getElementById("clearButton");
    const clearOutputButton = document.getElementById("clearOutputButton");

    const messages = document.getElementById("messages");
    const tokens = document.getElementById("tokens");
    const ast = document.getElementById("ast");
    const diagnostics = document.getElementById("diagnostics");
    const ir = document.getElementById("ir");
    const qbe = document.getElementById("qbe");

    const compileStatus = document.getElementById("compileStatus");

    const tabButtons = document.querySelectorAll(".tab");
    const outputPanels = document.querySelectorAll(".output-panel");

    let isCompiling = false;

    function setOutput(element, value) {
        if (element) {
            element.textContent = value ?? "";
        }
    }

    function showMessage(message) {
        setOutput(messages, message);
    }

    function formatTokens(data) {
        if (!Array.isArray(data) || data.length === 0) {
            return "No tokens available.";
        }

        const header = "TYPE\tVALUE\tLINE\tCOLUMN\n";
        const separator = "-".repeat(65) + "\n";

        const rows = data.map(token =>
            `${token.type}\t${token.value}\t${token.line}\t${token.column}`
        );

        return header + separator + rows.join("\n");
    }

    function formatDiagnostics(data, errors, warnings) {
        let output = "";

        if (Array.isArray(errors) && errors.length) {
            output += "ERRORS\n";
            output += "======\n";
            output += errors.map(item => `ERROR: ${item}`).join("\n");
            output += "\n\n";
        }

        if (Array.isArray(warnings) && warnings.length) {
            output += "WARNINGS\n";
            output += "========\n";
            output += warnings.map(item => `WARNING: ${item}`).join("\n");
            output += "\n\n";
        }

        if (Array.isArray(data) && data.length) {
            output += "SEMANTIC DIAGNOSTICS\n";
            output += "====================\n";

            output += data.map(item =>
                `${item.severity || "INFO"}: ${item.code || ""}\n` +
                `Line: ${item.line || 0}, Column: ${item.column || 0}\n` +
                `${item.message || ""}`
            ).join("\n\n");
        }

        return output || "No errors or warnings.";
    }

    function displayResult(data) {
        if (!data || typeof data !== "object") {
            showMessage("Invalid response received from server.");
            return;
        }

        setOutput(tokens, formatTokens(data.tokens));
        setOutput(ast, data.ast || "No AST available.");
        setOutput(
            diagnostics,
            formatDiagnostics(data.diagnostics, data.errors, data.warnings)
        );
        setOutput(ir, data.ir || "No Student IR available.");
        setOutput(qbe, data.qbe || "No QBE output available.");

        if (data.success) {
            showMessage(
                "Compilation successful!\n\n" +
                `Stage: ${data.stage || "completed"}\n\n` +
                `Executable: ${data.executable || "Generated successfully."}`
            );

            if (compileStatus) {
                compileStatus.textContent = "Compilation successful";
            }
        } else {
            const errors = Array.isArray(data.errors) ? data.errors : [];

            showMessage(
                "Compilation failed.\n\n" +
                `Stage: ${data.stage || "unknown"}\n\n` +
                (errors.length
                    ? errors.join("\n\n")
                    : data.error || "Unknown compilation error.")
            );

            if (compileStatus) {
                compileStatus.textContent = "Compilation failed";
            }
        }
    }

    async function compileCode() {
        if (isCompiling) return;

        const source = editor.value;

        if (!source.trim()) {
            showMessage("Please enter some C Minor code.");
            return;
        }

        isCompiling = true;
        compileButton.disabled = true;
        compileButton.textContent = "Compiling...";

        if (compileStatus) {
            compileStatus.textContent = "Compiling...";
        }

        showMessage("Compilation in progress...");

        try {
            const response = await fetch("/api/compile", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ source: source })
            });

            const data = await response.json();

            displayResult(data);

            if (!response.ok && data.success !== false) {
                throw new Error(`Server error: ${response.status}`);
            }

        } catch (error) {
            console.error("Compiler request error:", error);

            showMessage(
                "Request failed:\n\n" + error.message
            );

            if (compileStatus) {
                compileStatus.textContent = "Request failed";
            }

        } finally {
            isCompiling = false;
            compileButton.disabled = false;
            compileButton.textContent = "Compile";
        }
    }

    function clearEditor() {
        editor.value = "";
        editor.focus();

        if (compileStatus) {
            compileStatus.textContent = "Ready";
        }
    }

    function clearOutput() {
        setOutput(messages, "Welcome to PyCMinor Online Compiler.\n\nWrite your C Minor program and click Compile.");
        setOutput(tokens, "");
        setOutput(ast, "");
        setOutput(diagnostics, "");
        setOutput(ir, "");
        setOutput(qbe, "");

        if (compileStatus) {
            compileStatus.textContent = "Ready";
        }
    }

    function switchTab(button) {
        const target = button.dataset.tab;

        tabButtons.forEach(tab => {
            tab.classList.remove("active");
        });

        outputPanels.forEach(panel => {
            panel.classList.remove("active");
        });

        button.classList.add("active");

        const targetPanel = document.getElementById(target);

        if (targetPanel) {
            targetPanel.classList.add("active");
        }
    }

    compileButton.addEventListener("click", compileCode);
    clearButton.addEventListener("click", clearEditor);
    clearOutputButton.addEventListener("click", clearOutput);

    tabButtons.forEach(button => {
        button.addEventListener("click", () => switchTab(button));
    });

    editor.addEventListener("keydown", event => {
        if (event.key === "Tab") {
            event.preventDefault();

            const start = editor.selectionStart;
            const end = editor.selectionEnd;

            editor.value =
                editor.value.substring(0, start) +
                "    " +
                editor.value.substring(end);

            editor.selectionStart = editor.selectionEnd = start + 4;
        }

        if (event.ctrlKey && event.key === "Enter") {
            event.preventDefault();
            compileCode();
        }
    });

    // Update editor line information.
    editor.addEventListener("input", () => {
        const position = editor.selectionStart;
        const beforeCursor = editor.value.substring(0, position);
        const lines = beforeCursor.split("\n");

        const line = lines.length;
        const column = lines[lines.length - 1].length + 1;

        const lineInfo = document.getElementById("lineInfo");

        if (lineInfo) {
            lineInfo.textContent = `Line ${line}, Column ${column}`;
        }
    });

    showMessage(
        "Welcome to PyCMinor Online Compiler.\n\nWrite your C Minor program and click Compile."
    );
});
