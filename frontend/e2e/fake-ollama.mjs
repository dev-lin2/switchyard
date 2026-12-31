// Stands in for Ollama, so answers are instant and always the same. A word in the message picks the behaviour.
import { createServer } from 'node:http'

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function* reply({ content, images }) {
  if (images) yield { content: 'INVOICE 1042\nTotal 179.85' }
  else if (content.includes('THINK')) {
    yield { thinking: 'Weighing both sides.' }
    yield { content: 'Here is my conclusion.' }
  } else if (content.includes('SLOW')) {
    for (let i = 1; i <= 100; i++) {
      yield { content: `word${i} ` }
      await wait(100)
    }
  } else if (content.includes('HOSTILE')) {
    yield { content: 'Before <img src="x" onerror="window.hacked = true"><script>window.hacked = true</script> after' }
  } else yield { content: `**You said:** ${content}` }
}

createServer(async (request, response) => {
  const send = (status, data) => response.writeHead(status, { 'Content-Type': 'application/json' }).end(JSON.stringify(data))
  if (request.url === '/api/tags') return send(200, { models: ['test-chat', 'test-ocr', 'brand-new'].map((n) => ({ name: `${n}:latest` })) })
  if (request.url === '/api/ps') return send(200, { models: [] })
  if (request.url !== '/api/chat') return send(200, {})
  let body = ''
  for await (const part of request) body += part
  const message = JSON.parse(body).messages.at(-1)
  if (message.content.includes('BREAK')) return send(500, { error: 'the test model broke' })
  response.writeHead(200, { 'Content-Type': 'application/x-ndjson' })
  for await (const part of reply(message)) {
    if (response.destroyed) return
    response.write(JSON.stringify({ message: { role: 'assistant', ...part }, done: false }) + '\n')
  }
  response.end(JSON.stringify({ message: { content: '' }, done: true, done_reason: 'stop', prompt_eval_count: 5, eval_count: 5 }) + '\n')
}).listen(Number(process.env.PORT), '127.0.0.1')
