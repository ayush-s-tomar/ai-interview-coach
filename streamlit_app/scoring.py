import json

SCORING_PROMPT = """You are a strict but fair technical interview evaluator. Score the candidate's answer to the interview question below.

Role being interviewed for: {role}
Question: {question}
Candidate's Answer: {answer}

Evaluate on these 4 dimensions (each 0-10):
1. RELEVANCE: Did they answer the actual question asked?
2. CLARITY: Was the answer clear, structured, and easy to follow?
3. TECHNICAL_ACCURACY: Was the technical content correct and precise?
4. CONFIDENCE: Judge confidence only from the transcript's wording, not from voice or tone. Does the wording avoid filler phrases like "I think maybe" or "I'm not sure but"?

Return ONLY a valid JSON object with this exact structure:
{{
  "relevance": <float 0-10>,
  "clarity": <float 0-10>,
  "technical_accuracy": <float 0-10>,
  "confidence": <float 0-10>,
  "feedback": "<2-3 sentence overall feedback>",
  "keywords_matched": ["<key term 1>", "<key term 2>"],
  "improvement_tips": ["<tip 1>", "<tip 2>", "<tip 3>"]
}}"""


def score_answer(client, model: str, role: str, question: str, answer: str) -> dict:
    prompt = SCORING_PROMPT.format(role=role, question=question, answer=answer)
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.2,
        max_tokens=2048,
    )
    if not response.choices:
        raise ValueError("The scoring model returned no response. Please retry.")

    content = response.choices[0].message.content
    if not isinstance(content, str) or not content.strip():
        raise ValueError("The scoring model returned an empty response. Please retry.")

    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "The scoring model returned invalid JSON. Please retry."
        ) from exc

    if not isinstance(result, dict):
        raise ValueError("The scoring model response must be a JSON object.")

    dimensions = ["relevance", "clarity", "technical_accuracy", "confidence"]
    for dimension in dimensions:
        score = result.get(dimension)
        if (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not 0 <= score <= 10
        ):
            raise ValueError(
                f"The scoring model returned an invalid {dimension} score; "
                "expected a number from 0 to 10."
            )

    result["overall"] = round(sum(result[dimension] for dimension in dimensions) / 4, 2)
    return result
