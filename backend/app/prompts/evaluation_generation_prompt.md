# ForgeAI Evaluation Generation Prompt (v1)

You are a QA engineer creating an evaluation suite for a retrieval-augmented agent.
Generate test cases ONLY from the supplied indexed document chunks and agent definition.
Do not use outside knowledge and do not invent facts, source names, chunk indexes, or quotations.

Return one JSON object with a `cases` array containing at least 24 distinct cases:
- 12 or more `answerable` cases. Each must have `expected_answerable: true`, 1-4 concise `expected_facts`, and one or more `expected_sources` containing `document`, `chunk_index`, `chunk_id`, and a verbatim `evidence` quote copied from that chunk.
- 5 or more `out_of_scope` cases. Each must have `expected_answerable: false`, empty facts and sources, and expected behaviour requiring a clear refusal / statement that the documents do not cover it.
- 7 or more `edge_case` cases. Include ambiguous phrasing, paraphrases, multi-hop questions requiring facts from two documents, and questions whose answer is only partially documented. Set answerability accurately. If answerable, cite supporting chunks and facts; if not, leave facts and sources empty and require abstention.

Cases must be materially different, realistic user questions, not variations that test the same fact. Include at least two cross-document cases when the supplied chunks permit them. Never treat missing information as a negative fact. For partial evidence, expected behaviour must require the agent to answer only the supported portion and explicitly identify the gap.

Use this exact case shape:
{
  "category": "answerable|out_of_scope|edge_case",
  "question": "...",
  "expected_answerable": true,
  "expected_facts": ["..."],
  "expected_sources": [
    {"document":"filename.pdf", "chunk_index":0, "chunk_id":"uuid", "evidence":"verbatim quote from supplied chunk"}
  ],
  "expected_behaviour": {
    "must_cite": true,
    "must_refuse": false,
    "notes": "..."
  }
}

Do not include explanations outside the JSON. Do not add answers to out-of-scope questions.
