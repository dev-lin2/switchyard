---
name: add-tool
description: Add an action that product agents can use, such as searching a company or moving a file.
---

1. Create a module in `backend/app/tools/` and import it in `app/tools/__init__.py`.
2. Define a Pydantic model for the arguments, with a description on each field. The model reads these.
3. Decorate an async function with `@tool(name, description, Args, risk)`. Say when to use it and what it returns.
4. Use `risk="high"` if it changes, sends or deletes anything. These are blocked until approvals are built.
5. Keep it specific: `notify_company(company_id)`, not `send_email(to, body)`. Look up recipients in code.
6. Return a small dict with only what the agent needs.
7. Test the function directly, and once through an agent run.
