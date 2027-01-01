# Limits

What this version does not do yet, and what to plan for.

- **Run one `api` container.** Rate limits and the sign-in lockout are kept in its memory. **Requests at once** is counted separately in the API and in each worker.
- **Agents have only two read-only example tools.** High-risk tools are blocked until approvals exist.
- **Interrupted agent runs are not retried.** They are marked failed, because their tools may already have acted.
- **Not built yet:** SharePoint triggers, approvals and email.

## What is stored

| | Kept |
|---|---|
| Chats | Until 90 days without a new message |
| Agent runs, with their input, steps and result | Until the log retention period ends |
| Request logs | Same period. They never hold prompts, files or answers |
| Files and results from Image to text | Never |

An admin can change these periods under **Settings**.
