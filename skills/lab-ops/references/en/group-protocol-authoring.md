# Authoring High-Quality Group Protocols

When turning a lab discussion into a Group Protocol:

1. **Distill the one-line standard first**: one concrete, falsifiable sentence capturing the non-negotiable bar.
2. **State scope and non-scope**: clarify who uses it and what is explicitly excluded.
3. **Write a scannable Quick Reference (Section 2)**: a compact table or 3–7 bullets usable in under one minute.
4. **Make the Standard Procedure (Section 4) executable**: break into numbered steps specifying Input → Action → Output → Pass criterion. Replace vague words ("appropriate", "briefly") with concrete numbers or thresholds.
5. **Keep checklists binary (Section 6)**: every checkbox item must be clearly pass/fail before sign-off.
6. **Capture real pitfalls (Section 7)**: record failure modes learned in practice.
7. **Replace every `TBD:` placeholder** before finalizing and run `python scripts/lab_protocol.py check` until it reports `0 error(s)`.
