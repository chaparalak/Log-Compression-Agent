from __future__ import annotations

import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .pipeline import PipelineOptions, run_pipeline
from .qa import answer_question


class LogAgentGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Log Compression Agent")
        self.root.geometry("1050x760")

        self.input_path = tk.StringVar(value="")
        self.output_path = tk.StringVar(value="llm_payload.json")
        self.format_var = tk.StringVar(value="raw")

        self.message_field = tk.StringVar(value="message")
        self.timestamp_field = tk.StringVar(value="timestamp")
        self.level_field = tk.StringVar(value="level")
        self.service_field = tk.StringVar(value="service")
        self.default_service = tk.StringVar(value="unknown")

        self.window_minutes = tk.IntVar(value=5)
        self.max_templates = tk.IntVar(value=80)
        self.max_anomalies = tk.IntVar(value=40)
        self.error_context_before = tk.IntVar(value=25)
        self.error_context_after = tk.IntVar(value=50)

        self.status = tk.StringVar(value="Ready")
        self.question = tk.StringVar(value="what went wrong?")

        self._build()

    def _build(self) -> None:
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill="both", expand=True)

        file_frame = ttk.LabelFrame(main, text="Files", padding=10)
        file_frame.pack(fill="x")

        ttk.Label(file_frame, text="Input log file").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(file_frame, textvariable=self.input_path).grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ttk.Button(file_frame, text="Browse", command=self._browse_input).grid(row=0, column=2, padx=4, pady=4)

        ttk.Label(file_frame, text="Output payload").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(file_frame, textvariable=self.output_path).grid(row=1, column=1, sticky="ew", padx=4, pady=4)
        ttk.Button(file_frame, text="Save As", command=self._browse_output).grid(row=1, column=2, padx=4, pady=4)
        file_frame.columnconfigure(1, weight=1)

        opts = ttk.LabelFrame(main, text="Pipeline Options", padding=10)
        opts.pack(fill="x", pady=(10, 0))

        ttk.Label(opts, text="Log format").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        format_box = ttk.Combobox(opts, textvariable=self.format_var, values=["raw", "json"], state="readonly", width=10)
        format_box.grid(row=0, column=1, sticky="w", padx=4, pady=4)
        format_box.bind("<<ComboboxSelected>>", lambda _: self._toggle_json_fields())

        ttk.Label(opts, text="Window minutes").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(opts, textvariable=self.window_minutes, width=10).grid(row=0, column=3, sticky="w", padx=4, pady=4)

        ttk.Label(opts, text="Max templates").grid(row=0, column=4, sticky="w", padx=4, pady=4)
        ttk.Entry(opts, textvariable=self.max_templates, width=10).grid(row=0, column=5, sticky="w", padx=4, pady=4)

        ttk.Label(opts, text="Max anomalies").grid(row=0, column=6, sticky="w", padx=4, pady=4)
        ttk.Entry(opts, textvariable=self.max_anomalies, width=10).grid(row=0, column=7, sticky="w", padx=4, pady=4)

        ttk.Label(opts, text="Error ctx before").grid(row=1, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(opts, textvariable=self.error_context_before, width=10).grid(row=1, column=1, sticky="w", padx=4, pady=4)

        ttk.Label(opts, text="Error ctx after").grid(row=1, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(opts, textvariable=self.error_context_after, width=10).grid(row=1, column=3, sticky="w", padx=4, pady=4)

        self.json_fields = ttk.LabelFrame(main, text="JSON Field Mapping", padding=10)
        self.json_fields.pack(fill="x", pady=(10, 0))

        ttk.Label(self.json_fields, text="message").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(self.json_fields, textvariable=self.message_field, width=18).grid(row=0, column=1, padx=4, pady=4)
        ttk.Label(self.json_fields, text="timestamp").grid(row=0, column=2, sticky="w", padx=4, pady=4)
        ttk.Entry(self.json_fields, textvariable=self.timestamp_field, width=18).grid(row=0, column=3, padx=4, pady=4)
        ttk.Label(self.json_fields, text="level").grid(row=0, column=4, sticky="w", padx=4, pady=4)
        ttk.Entry(self.json_fields, textvariable=self.level_field, width=18).grid(row=0, column=5, padx=4, pady=4)
        ttk.Label(self.json_fields, text="service").grid(row=0, column=6, sticky="w", padx=4, pady=4)
        ttk.Entry(self.json_fields, textvariable=self.service_field, width=18).grid(row=0, column=7, padx=4, pady=4)

        raw_fields = ttk.LabelFrame(main, text="Raw Log Option", padding=10)
        raw_fields.pack(fill="x", pady=(10, 0))
        ttk.Label(raw_fields, text="Default service").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(raw_fields, textvariable=self.default_service, width=18).grid(row=0, column=1, padx=4, pady=4)

        action_frame = ttk.Frame(main)
        action_frame.pack(fill="x", pady=(10, 6))
        ttk.Button(action_frame, text="Run Compression", command=self._run).pack(side="left")
        ttk.Label(action_frame, textvariable=self.status).pack(side="left", padx=12)

        ask_frame = ttk.LabelFrame(main, text="Ask", padding=10)
        ask_frame.pack(fill="x")
        ttk.Label(ask_frame, text="Question").grid(row=0, column=0, sticky="w", padx=4, pady=4)
        ttk.Entry(ask_frame, textvariable=self.question).grid(row=0, column=1, sticky="ew", padx=4, pady=4)
        ask_frame.columnconfigure(1, weight=1)

        result_frame = ttk.LabelFrame(main, text="Result", padding=10)
        result_frame.pack(fill="both", expand=True)

        answer_frame = ttk.LabelFrame(result_frame, text="Answer", padding=8)
        answer_frame.pack(fill="x")
        self.answer_text = tk.Text(answer_frame, wrap="word", height=8)
        self.answer_text.pack(fill="x")

        payload_frame = ttk.LabelFrame(result_frame, text="Payload JSON", padding=8)
        payload_frame.pack(fill="both", expand=True, pady=(10, 0))
        self.result_text = tk.Text(payload_frame, wrap="none")
        self.result_text.pack(fill="both", expand=True)

        self._toggle_json_fields()

    def _toggle_json_fields(self) -> None:
        state = "normal" if self.format_var.get() == "json" else "disabled"
        for child in self.json_fields.winfo_children():
            if isinstance(child, ttk.Entry):
                child.state([state] if state == "disabled" else ["!disabled"])

    def _browse_input(self) -> None:
        path = filedialog.askopenfilename(
            title="Select input log file",
            filetypes=[("Log files", "*.log *.txt *.ndjson *.json"), ("All files", "*.*")],
        )
        if path:
            self.input_path.set(path)

    def _browse_output(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save payload as",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if path:
            self.output_path.set(path)

    def _run(self) -> None:
        try:
            in_path = Path(self.input_path.get().strip())
            out_path = Path(self.output_path.get().strip())
            opts = PipelineOptions(
                input_path=in_path,
                format=self.format_var.get(),
                message_field=self.message_field.get().strip(),
                timestamp_field=self.timestamp_field.get().strip(),
                level_field=self.level_field.get().strip(),
                service_field=self.service_field.get().strip(),
                default_service=self.default_service.get().strip() or "unknown",
                window_minutes=self.window_minutes.get(),
                max_templates=self.max_templates.get(),
                max_anomalies=self.max_anomalies.get(),
                error_context_before=self.error_context_before.get(),
                error_context_after=self.error_context_after.get(),
            )

            self.status.set("Processing logs...")
            self.root.update_idletasks()

            result = run_pipeline(opts)
            payload = result.payload
            question = self.question.get().strip()
            answer = ""
            if question:
                answer = answer_question(payload, question)
                payload["qa"] = {"question": question, "answer": answer}
            else:
                answer = "No question provided. Enter a question in the Ask section to get an analysis."

            out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

            summary = (
                f"events={result.event_count} templates={result.template_count} anomalies={result.anomaly_count}\n"
                f"payload={out_path.resolve()}\n\n"
            )
            answer_header = f"Question: {question or '(none)'}\n\n"
            body = json.dumps(payload, indent=2)
            self.answer_text.delete("1.0", tk.END)
            self.answer_text.insert("1.0", answer)
            self.result_text.delete("1.0", tk.END)
            self.result_text.insert("1.0", summary + answer_header + body)
            self.status.set("Done")
        except Exception as exc:
            self.status.set("Failed")
            messagebox.showerror("Run failed", str(exc))


def main() -> None:
    root = tk.Tk()
    app = LogAgentGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
