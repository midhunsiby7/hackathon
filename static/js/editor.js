// static/js/editor.js
document.addEventListener("DOMContentLoaded", () => {
  // IMPORTANT: Reuse the existing socket from socket.js instead of creating a new one
  // Wait for socket to be available from socket.js
  let socket;
  const waitForSocket = setInterval(() => {
    if (window.socket) {
      socket = window.socket;
      clearInterval(waitForSocket);
      initializeEditor();
    }
  }, 100);

  function initializeEditor() {
    // === CodeMirror Editor ===
    const editor = CodeMirror.fromTextArea(document.getElementById("codeEditor"), {
      mode: "python",
      theme: "material-darker",
      lineNumbers: true,
      indentUnit: 4,
      lineWrapping: true,
    });

    // Make editor globally accessible
    window.codeEditor = editor;

    // Set default code
    editor.setValue(`# Write your Python code here\nprint("Hello, CodeSphere!")\n`);

    const langSelect = document.getElementById("languageSelector");
    langSelect.addEventListener("change", () => {
      const mode = langSelect.options[langSelect.selectedIndex].dataset.mode;
      editor.setOption("mode", mode);
      
      // Set example code based on language
      const lang = langSelect.value;
      if (lang === "71") { // Python
        editor.setValue(`# Write your Python code here\nprint("Hello, CodeSphere!")\n`);
      } else if (lang === "63") { // JavaScript
        editor.setValue(`// Write your JavaScript code here\nconsole.log("Hello, CodeSphere!");\n`);
      } else if (lang === "54") { // C++
        editor.setValue(`#include <iostream>\nusing namespace std;\n\nint main() {\n    cout << "Hello, CodeSphere!" << endl;\n    return 0;\n}\n`);
      } else if (lang === "62") { // Java
        editor.setValue(`public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hello, CodeSphere!");\n    }\n}\n`);
      }
    });

    // === Terminal (xterm.js) ===
    const term = new Terminal({
      cols: 80,
      rows: 12,
      cursorBlink: true,
      theme: { 
        background: "#000000", 
        foreground: "#ffffff",
        cursor: "#4d90fe"
      },
    });
    term.open(document.getElementById("terminal"));
    term.writeln("🚀 CodeSphere Terminal Ready");
    term.writeln("Click [Run Code] to execute your code.");
    term.writeln("");
    term.write("> ");

    let buffer = "";
    let running = false;

    // === Run Button ===
    document.getElementById("runBtn").addEventListener("click", () => {
      if (running) {
        term.writeln("\r\n⚠️ Program already running. Please wait...\r\n");
        term.write("> ");
        return;
      }
      
      const code = editor.getValue().trim();
      if (!code) {
        term.writeln("\r\n⚠️ No code to run!\r\n");
        term.write("> ");
        return;
      }
      
      const lang = langSelect.value;
      term.clear();
      term.writeln("🚀 CodeSphere Terminal");
      term.writeln("─────────────────────────────────────────");
      term.writeln("▶️  Running your code...");
      term.writeln("");
      
      // Emit the event to backend
      const payload = { 
        code: code, 
        language_id: lang,
        room_id: ROOM_ID 
      };
      
      console.log("=== EMITTING start_run ===");
      console.log("Payload:", payload);
      console.log("Socket connected:", socket.connected);
      console.log("Socket ID:", socket.id);
      
      socket.emit("start_run", payload);
    });

    // === Terminal Keyboard Input ===
    term.onKey((e) => {
      const { key, domEvent } = e;
      if (!running) return; // only accept input if program is running
      
      // Backspace
      if (domEvent.keyCode === 8) {
        if (buffer.length > 0) {
          buffer = buffer.slice(0, -1);
          term.write("\b \b");
        }
        return;
      }
      
      // Enter
      if (domEvent.keyCode === 13) {
        term.write("\r\n");
        socket.emit("send_input", { 
          data: buffer + "\n",
          room_id: ROOM_ID 
        });
        buffer = "";
        return;
      }
      
      // Regular characters
      if (key.length === 1) {
        buffer += key;
        term.write(key);
      }
    });

    // === Socket Listeners ===
    socket.on("run_output", (data) => {
      console.log("=== RECEIVED run_output ===", data);
      if (data && data.text) {
        term.write(data.text.replace(/\n/g, "\r\n"));
      }
    });

    socket.on("run_error", (data) => {
      console.log("=== RECEIVED run_error ===", data);
      if (data && data.text) {
        term.write("\r\n❌ [Error] " + data.text.replace(/\n/g, "\r\n"));
      }
    });

    socket.on("run_started", () => {
      console.log("=== RECEIVED run_started ===");
      running = true;
      term.writeln("Process started. Waiting for output...\r\n");
    });

    socket.on("run_end", (data) => {
      console.log("=== RECEIVED run_end ===", data);
      running = false;
      const code = data.code || 0;
      const exitMsg = code === 0 ? "✅" : "❌";
      term.writeln(`\r\n\r\n${exitMsg} Process exited with code ${code}`);
      term.writeln("─────────────────────────────────────────");
      term.write("> ");
    });

    // Handle connection issues
    socket.on("code_execution_error", (data) => {
      console.error("=== RECEIVED code_execution_error ===", data);
      running = false;
      term.writeln(`\r\n\r\n❌ Error: ${data.message || "Failed to execute code"}`);
      term.writeln("─────────────────────────────────────────");
      term.write("> ");
    });

    console.log("Editor initialized with socket connection");
  }
});