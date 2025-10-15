from __future__ import annotations
import os
from typing import Optional

def is_llm_enabled() -> bool:
    return bool(os.getenv("OPENAI_API_KEY"))

def propose_patch_with_llm(repo_readme_text: str, instruction: str) -> Optional[str]:
    """Return a unified diff for README.md or None."""
    try:
        from openai import OpenAI
    except Exception:
        return None

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    client = OpenAI(api_key=api_key)
    system = (
        "You generate *unified diff* patches for a Git repository.\n"
        "Target file: README.md only.\n"
        "Respond with a valid unified diff (git diff -u) that updates README.md to reflect the user's instruction.\n"
        "Do not add explanations or backticks. Keep changes minimal."
    )
    user = (
        f"Current README.md contents:\n\n{repo_readme_text}\n\n"
        f"Instruction:\n{instruction}\n"
        "Output only the diff."
    )
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        resp = client.responses.create(
            model="gpt-4o-mini",
            input=[
                {"role":"system","content":system},
                {"role":"user","content":user}
            ],
            temperature=0.2,
            max_output_tokens=1200
        )
        text = resp.output_text.strip()
        if "diff --git a/README.md b/README.md" not in text:
            return None
        return text + ("" if text.endswith("\n") else "\n")
    except Exception:
        return None
