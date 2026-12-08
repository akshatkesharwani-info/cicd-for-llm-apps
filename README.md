# CI/CD for LLM Apps

A small company FAQ bot with a test suite, an evaluation gate and a GitHub Actions workflow, so a bad change to a prompt or to the retrieval code is stopped before it ships. It was run with a real LLM (`openai/gpt-oss-120b` through the Groq API).

## Problem

When someone changes a prompt or the retrieval code of an LLM app, nothing tells the team whether the answers got worse. Normal unit tests are not enough because LLM output changes from run to run.

## What it builds

1. **The app:** an FAQ bot that finds the matching policy text (keyword overlap), answers only from that text, cites the source id, says "I don't know" when nothing matches, and blocks prompt-injection attempts. If the LLM call fails, it falls back to a plain extracted answer.
2. **Unit tests (pytest):** 6 tests covering retrieval, the "I don't know" fallback, the attack guard, the prompt, the result fields and the LLM-failure fallback.
3. **Eval set:** 12 questions (10 normal, 1 the bot should not know, 1 prompt-injection attack). Each answer must contain the right words and cite the right source.
4. **Eval gate:** `eval/run_eval.py` measures accuracy, latency and estimated cost, and exits with code 1 if accuracy drops below 80%.
5. **GitHub Actions workflow:** install -> unit tests -> eval gate -> save the eval report -> deploy only if everything passed.

## Results (from the executed run)

| Check | Result |
|---|---|
| Unit tests | 6 of 6 passed |
| Eval accuracy (real LLM) | 12 of 12 (100%), threshold 80% |
| Average latency | 833.6 ms (p95 1,016 ms) |
| Estimated cost of the full eval | $0.000742 |
| Gate on the good version | PASSED, exit code 0 |
| Gate after a deliberate bad change | FAILED, accuracy 2 of 12 (16.7%), exit code 1 |
| Gate after restoring the good code | PASSED again, 12 of 12 |

**The bad change:** I replaced the retrieval step with an empty list, like a bad commit would. The app then answered "I don't know" to 8 normal questions, the gate failed with exit code 1, and in GitHub Actions that stops the deploy job. The 2 questions that still passed were the one the bot should not know and the attack question.

**Latency detail:** the first LLM call took 5.4 seconds. The other 9 LLM calls took 0.3 to 1.0 seconds. The 2 questions that never reach the LLM (no match, blocked attack) answered in under 1 ms.

## Project update checklist

- **Evaluation and accuracy:** 12-question eval with a keyword check and a source check on every answer, plus 6 unit tests, gated at 80%.
- **Source citations for RAG responses:** every answer returns the ids of the documents it used. The eval fails an answer if the expected source is not among them, and it checks that the "unknown" question returns no sources.
- **Cost and latency tracking:** every answer records latency and an estimated cost; the eval prints average latency, p95 and total cost, and fails the build if average latency goes above 8 seconds.
- **Fallbacks when the model does not know the answer:** no matching document -> "I don't know" with a support contact (no LLM call), attack phrases -> blocked, LLM error or empty reply -> plain extracted answer from the matched document.

## STAR summary

- **Situation:** Changes to an LLM app's prompt or retrieval code can quietly make answers worse, and ordinary tests do not notice.
- **Task:** Add a quality gate so a bad change cannot reach production.
- **Action:** Built an FAQ bot with source citations and fallbacks, 6 pytest tests, a 12-question eval that tracks accuracy, latency and cost, and a GitHub Actions workflow that runs tests and the eval before deploy.
- **Result:** With a real LLM the eval scored 12 of 12 at 834 ms average latency and about $0.0007 for the whole run; a deliberately broken retrieval step dropped accuracy to 16.7% and the gate returned exit code 1, which would block the deploy.

## How to run

1. Open `cicd_for_llm_apps.ipynb` in Google Colab.
2. Click Runtime > Run all.
3. Paste a free Groq API key when asked (https://console.groq.com), or press Enter to run in offline mock mode.
4. The notebook creates the project folder `llm_app` (app, tests, eval set, eval script, workflow, requirements) and runs everything in it.

To use the workflow on GitHub, put the `llm_app` files in a repository and add your key as a repository secret named `GROQ_API_KEY`. Without the secret, the app falls back to offline mock mode, so the pipeline still runs on pull requests from forks.

## Files

| File | What it is |
|---|---|
| `cicd_for_llm_apps.ipynb` | The Colab notebook with the full run |
| `requirements.txt` | Python packages |

## Limitations

- **The GitHub Actions workflow was not run on GitHub.** The notebook only checks that the YAML is valid and lists its jobs and steps. The deploy job is a placeholder that prints a message.
- **The eval set is small and loose.** 12 questions and a substring check: for example "1" is accepted as the warranty answer if it appears anywhere in the reply. It shows the gate works, not that the bot is 100% accurate in general.
- **The eval questions were written for the same 6 documents.** There is no separate test set, so 12 of 12 is expected.
- **Retrieval is keyword overlap, not embeddings,** so differently worded questions may not find the right document.
- **The cost is an estimate** from token counts and rough per-million-token prices written in the code, not from a bill.
- **Latency was measured from Colab** and includes the first slow call.

## Skills

Python, pytest, GitHub Actions, LLM evaluation, CI/CD, prompt injection guardrails, RAG with source citations, cost and latency tracking, Groq API
