# Agent architecture

An allowlisted LangGraph supervisor routes to exploration, forecast evaluation or strategy evaluation. Data-quality and evidence-validation nodes are shared. Strategy evaluation runs forecast, settlement and risk tools before generating the report. The API records trace events during processing. The graph has a recursion budget and configured Groq routing attempts are bounded.

The default supervisor is deterministic. If both `GROQ_API_KEY` and `GROQ_MODEL` are configured, Groq can classify the objective into a Pydantic enum. Unexpected fields, provider errors and malformed output trigger deterministic fallback. The model receives the user objective and routing schema. Retrieved documents and numeric results are excluded from routing. The graph controls all tool parameters. User-requested execution approval has explicit accept and decline transitions in the API.

Numeric evidence records carry a stable key, a value, a unit and a period-end timestamp. The validator rejects missing references, unit mismatches, conflicting times and numeric mismatches. Reports render directly from the verified fields. Workflow state and events are available from the runs API.
