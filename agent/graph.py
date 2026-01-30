from dotenv import load_dotenv
from langchain.globals import set_verbose, set_debug
from langchain_groq.chat_models import ChatGroq
from langgraph.constants import END
from langgraph.graph import StateGraph
from langgraph.prebuilt import create_react_agent
from langchain_core.globals import set_verbose, set_debug

import json
from pydantic import ValidationError

from agent.tools import search
from agent.prompts import *
from agent.states import *
from agent.tools import write_file, read_file, get_current_directory, list_files

_ = load_dotenv()

set_debug(True)
set_verbose(True)

llm = ChatGroq(model="openai/gpt-oss-120b")


def planner_agent(state: dict) -> dict:
    """Converts user prompt into a structured Plan."""
    user_prompt = state["user_prompt"]
    resp = llm.with_structured_output(Plan).invoke(
        planner_prompt(user_prompt)
    )
    if resp is None:
        raise ValueError("Planner did not return a valid response.")
    return {"plan": resp}


def architect_agent(state):
    """
    This version avoids Groq tool-calling JSON parsing issues by:
    1) Asking the model to output STRICT JSON text only
    2) Parsing via json.loads
    3) Validating with the Pydantic schema (TaskPlan)
    """

    # Build a strict JSON-only instruction prompt
    architect_prompt = f"""
You are a software architect.

Return ONLY valid JSON. Do NOT use markdown, backticks, or extra commentary.
Use only plain ASCII characters.
Do not include duplicate filepaths.

JSON Schema:
{{
  "implementation_steps": [
    {{
      "filepath": "relative/path/to/file.py",
      "task_description": "What to implement in this file"
    }}
  ]
}}

User request:
{state.get("user_prompt", "")}

Planner output:
{state.get("plan", "")}
""".strip()

    # Ask the model for JSON (NOT tool calls)
    raw = llm.invoke(architect_prompt).content

    # Parse JSON safely
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Try to salvage JSON if model accidentally adds text around it
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            data = json.loads(raw[start : end + 1])
        else:
            raise RuntimeError(f"Architect did not return JSON.\nRaw output:\n{raw}")

    # Optional: remove duplicate filepaths (extra safety)
    if isinstance(data, dict) and "implementation_steps" in data and isinstance(data["implementation_steps"], list):
        seen = set()
        unique_steps = []
        for step in data["implementation_steps"]:
            fp = step.get("filepath")
            if fp and fp not in seen:
                unique_steps.append(step)
                seen.add(fp)
        data["implementation_steps"] = unique_steps

    # Validate against your Pydantic schema TaskPlan
    try:
        task_plan = TaskPlan.model_validate(data)
    except ValidationError as e:
        raise RuntimeError(
            "Architect JSON did not match TaskPlan schema.\n"
            f"Validation error:\n{e}\n\nRaw output:\n{raw}"
        )

    # IMPORTANT: return state update in the same shape your graph expects.
    # If your next nodes expect a key like "task_plan", keep it.
    return {**state, "task_plan": task_plan}


def coder_agent(state: dict) -> dict:
    """LangGraph tool-using coder agent."""
    coder_state: CoderState = state.get("coder_state")
    if coder_state is None:
        coder_state = CoderState(task_plan=state["task_plan"], current_step_idx=0)

    steps = coder_state.task_plan.implementation_steps
    if coder_state.current_step_idx >= len(steps):
        return {"coder_state": coder_state, "status": "DONE"}

    current_task = steps[coder_state.current_step_idx]
    existing_content = read_file.run(current_task.filepath)

    system_prompt = coder_system_prompt()
    user_prompt = (
        f"Task: {current_task.task_description}\n"
        f"File: {current_task.filepath}\n"
        f"Existing content:\n{existing_content}\n"
        "Use write_file(path, content) to save your changes."
    )

    coder_tools = [read_file, write_file, list_files, get_current_directory, search]
    react_agent = create_react_agent(llm, coder_tools)

    messages = [{"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}]
    try:
        react_agent.invoke({"messages": messages})
    except Exception as e:
        # Retry once with a stricter instruction if the model calls an invalid tool.
        err_text = str(e)
        if "tool call validation failed" in err_text or "tool_use_failed" in err_text:
            retry_prompt = (
                user_prompt
                + "\n\nIMPORTANT: Only call these tools: read_file, write_file, list_files, get_current_directory. "
                  "If writing, you must call write_file with both path and content as strings. "
                  "Do not call any other tool names."
            )
            retry_messages = [{"role": "system", "content": system_prompt},
                              {"role": "user", "content": retry_prompt}]
            react_agent.invoke({"messages": retry_messages})
        else:
            raise

    coder_state.current_step_idx += 1
    return {"coder_state": coder_state}


graph = StateGraph(dict)

graph.add_node("planner", planner_agent)
graph.add_node("architect", architect_agent)
graph.add_node("coder", coder_agent)

graph.add_edge("planner", "architect")
graph.add_edge("architect", "coder")
graph.add_conditional_edges(
    "coder",
    lambda s: "END" if s.get("status") == "DONE" else "coder",
    {"END": END, "coder": "coder"}
)

graph.set_entry_point("planner")
agent = graph.compile()
if __name__ == "__main__":
    result = agent.invoke({"user_prompt": "Build a colourful modern todo app in html css and js"},
                          {"recursion_limit": 100})
    print("Final State:", result)
