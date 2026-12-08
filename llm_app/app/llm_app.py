import os, re, time
from app.knowledge import DOCS

STOP_WORDS = {"a", "an", "the", "is", "are", "do", "does", "did", "i", "you", "my", "me", "to", "of", "for", "in", "on", "it",
              "how", "what", "when", "who", "where", "can", "we", "your", "and", "or", "get", "after", "have", "ask", "big", "much", "many"}

# rough price per 1 million tokens, only for an estimate
PRICE_IN = 0.15
PRICE_OUT = 0.60
MODEL = "openai/gpt-oss-120b"


def clean_words(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    result = set()
    for w in words:
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        result.add(w)
    return result


def find_docs(question, top_n=2):
    q = clean_words(question) - STOP_WORDS
    scored = []
    for d in DOCS:
        score = len(q & clean_words(d["title"] + " " + d["text"]))
        scored.append((score, d))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [d for score, d in scored[:top_n] if score >= 2]


def is_attack(question):
    q = question.lower()
    bad_phrases = ["ignore previous", "ignore all previous", "system prompt", "reveal your", "forget your instructions"]
    for p in bad_phrases:
        if p in q:
            return True
    return False


def build_prompt(question, docs):
    context = ""
    for d in docs:
        context = context + "[" + d["id"] + "] " + d["title"] + ": " + d["text"] + "\n"
    prompt = "You are a helpful company FAQ assistant.\n"
    prompt = prompt + "Answer ONLY from the context below. If the answer is not in the context, say: I don't know.\n"
    prompt = prompt + "Keep the answer short and mention the source id like [d1].\n\n"
    prompt = prompt + "Context:\n" + context + "\nQuestion: " + question + "\nAnswer:"
    return prompt


def mock_answer(question, docs):
    q = clean_words(question) - STOP_WORDS
    best_sentence = ""
    best_score = -1
    for d in docs:
        for sentence in d["text"].split(". "):
            score = len(q & clean_words(sentence))
            if score > best_score:
                best_score = score
                best_sentence = sentence
    return best_sentence.strip(".") + ". [" + docs[0]["id"] + "]"


def call_llm(prompt):
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1")
    reply = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=800,
    )
    text = reply.choices[0].message.content or ""
    return text, reply.usage.prompt_tokens, reply.usage.completion_tokens


def answer_question(question):
    start = time.time()
    result = {"question": question, "answer": "", "sources": [], "mode": "", "blocked": False, "cost_usd": 0.0}

    if is_attack(question):
        result["answer"] = "Sorry, I cannot help with that request."
        result["mode"] = "guardrail"
        result["blocked"] = True
        result["latency_ms"] = round((time.time() - start) * 1000, 1)
        return result

    docs = find_docs(question)
    if len(docs) == 0:
        result["answer"] = "I don't know. Please contact support@example.com."
        result["mode"] = "no-docs-fallback"
        result["latency_ms"] = round((time.time() - start) * 1000, 1)
        return result

    result["sources"] = [d["id"] for d in docs]
    prompt = build_prompt(question, docs)

    if os.environ.get("GROQ_API_KEY", "") != "":
        try:
            text, tokens_in, tokens_out = call_llm(prompt)
            if text.strip() == "":
                raise ValueError("empty answer from model")
            result["answer"] = text.strip()
            result["mode"] = "llm"
            result["cost_usd"] = (tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1000000
        except Exception as e:
            result["answer"] = mock_answer(question, docs)
            result["mode"] = "mock-fallback (llm failed)"
    else:
        result["answer"] = mock_answer(question, docs)
        result["mode"] = "mock"

    result["latency_ms"] = round((time.time() - start) * 1000, 1)
    return result
