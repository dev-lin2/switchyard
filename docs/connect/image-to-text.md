---
pageClass: uses-address
---

# Image to text by API

[Create an API key](./api-key.md) that can use **Image to text**, then send a PDF or picture:

```bash
curl http://localhost:8000/v1/ocr -H "Authorization: Bearer $KEY" -F file=@scan.pdf
```

The answer has all the `text`, and each page under `pages`.

- If `complete` is `false`, some text is missing. Raise the model's **Max output tokens**.
- Each page's `source` says whether its text came from the `file` or the `model`.
- To always use the model, add `-F read_as_image=true`. That also happens when you send `prompt` or `json_schema`, or when an admin has changed the task's prompt.

Scans can take minutes, so give your app a long timeout.

## Get set fields as JSON

Send `prompt` to say what you want, and `json_schema` to fix the shape of the answer:

```bash
curl http://localhost:8000/v1/ocr -H "Authorization: Bearer $KEY" -F file=@invoice.pdf \
  -F prompt="Extract the invoice details. Leave GST and totals out of items." \
  -F json_schema='{"type":"object","properties":{"invoice_number":{"type":"string"},"total":{"type":"number"}},"required":["invoice_number","total"]}'
```

Each page's answer is in `pages[].data`. A PDF gives one answer per page, so your app combines them.

- A prompt alone is not enough for an app, because models often add extra text around the JSON.
- `data` is `null` if the model did not return valid JSON, for example because it hit its output limit.
- The schema fixes the shape, not the facts. Models can misread values, so check the ones that matter.
