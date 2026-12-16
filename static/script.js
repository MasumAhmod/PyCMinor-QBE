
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

    function formatTokens(data) {
        if (!Array.isArray(data) || data.length === 0) {
            return "No tokens available.";
        }

        const header = "TYPE\tVALUE\tLINE\tCOLUMN\n";
        const separator = "-".repeat(65) + "\n";

        return header + separator + data.map(token =>
            `${token.type}\t${token.value}\t${token.line}\t${token.column}`
        ).join("\n");
    }

    function formatDiagnostics(data, errors, warnings) {
        let output = "";

        if (Array.isArray(errors) && errors.length) {
            output += "ERRORS\n======\n";
            output += errors.map(item => `ERROR: ${item}`).join("\n");
            output += "\n\n";
        }

        if (Array.isArray(warnings) && warnings.length) {
            output += "WARNINGS\n========\n";
            output += warnings.map(item => `WARNING: ${item}`).join("\n");
            output += "\n\n";
        }

        if (Array.isArray(data) && data.length) {
            output += "SEMANTIC DIAGNOSTICS\n====================\n";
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
            setOutput(messages, "Invalid response received from server.");
            return;
        }

        // Update compiler output tabs.
        setOutput(tokens, formatTokens(data.tokens));
        setOutput(ast, data.ast || "No AST available.");

        setOutput(
            diagnostics,
            formatDiagnostics(
                data.diagnostics,
                data.errors,
                data.warnings
            )
        );

        setOutput(ir, data.ir || "No Student IR available.");
        setOutput(qbe, data.qbe || "No QBE output available.");

        if (data.success) {

            // Show the program's printed output first.
            let programOutput = data.output ?? "";

            // If the program printed nothing, show its nonzero exit code.
            if (
                programOutput.trim() === "" &&
                data.exit_code !== undefined &&
                data.exit_code !== null &&
                Number(data.exit_code) !== 0
            ) {
                programOutput = String(data.exit_code);
            }

            setOutput(messages, programOutput);

            if (compileStatus) {
                compileStatus.textContent = "Compilation successful";
            }

        } else {

            // Compilation or execution failed.
            setOutput(
                messages,
                data.error || (
                    Array.isArray(data.errors) && data.errors.length
                        ? data.errors.join("\n")
                        : "Compilation or execution failed."
                )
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
            setOutput(messages, "Please enter some C Minor code.");
            return;
        }

        isCompiling = true;

        compileButton.disabled = true;
        compileButton.textContent = "Running...";

        if (compileStatus) {
            compileStatus.textContent = "Running...";
        }

        setOutput(messages, "");

        try {
            const response = await fetch("/api/compile", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ source })
            });

            const data = await response.json();

            if (!response.ok && !data.error && !data.errors) {
                data.error = `Server error: ${response.status}`;
            }

            displayResult(data);

        } catch (error) {
            setOutput(
                messages,
                error.message || "Request failed."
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
        setOutput(messages, "");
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

    // Button events.
    compileButton.addEventListener("click", compileCode);
    clearButton.addEventListener("click", clearEditor);
    clearOutputButton.addEventListener("click", clearOutput);

    // Tab events.
    tabButtons.forEach(button => {
        button.addEventListener("click", () => {
            switchTab(button);
        });
    });

    // Editor keyboard shortcuts.
    editor.addEventListener("keydown", event => {

        // Tab key inserts four spaces.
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

        // Ctrl + Enter compiles the program.
        if (event.ctrlKey && event.key === "Enter") {
            event.preventDefault();
            compileCode();
        }
    });

    // Editor line and column information.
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

    // Initial state.
    setOutput(messages, "");
});
