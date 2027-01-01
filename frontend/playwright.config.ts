import { randomBytes } from 'node:crypto'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig, devices } from '@playwright/test'
import { admin, signedIn } from './e2e/helpers'

const app = 'http://127.0.0.1:8020'
const model = 'http://127.0.0.1:8021'
const database = join(tmpdir(), `switchyard-e2e-${randomBytes(6).toString('hex')}.db`).replaceAll('\\', '/')

// Runs the real server and the built console, with an empty database and a stand-in for the model.
export default defineConfig({
  testDir: 'e2e',
  forbidOnly: !!process.env.CI,
  workers: 3,
  reporter: process.env.CI ? [['github'], ['list']] : 'list',
  use: { baseURL: app, channel: 'chrome', trace: 'retain-on-failure', ...devices['Desktop Chrome'] },
  projects: [
    { name: 'sign in', testMatch: 'sign-in.setup.ts' },
    { name: 'console', testMatch: '*.spec.ts', dependencies: ['sign in'], use: { storageState: signedIn } },
  ],
  webServer: [
    { command: 'node e2e/fake-ollama.mjs', url: `${model}/api/tags`, env: { PORT: '8021' } },
    {
      command: 'uv run alembic upgrade head && uv run python -m app.seed && uv run uvicorn app.main:app --host 127.0.0.1 --port 8020',
      cwd: '../backend',
      url: `${app}/health`,
      env: {
        DATABASE_URL: `sqlite+aiosqlite:///${database}`,
        ENCRYPTION_KEY: randomBytes(32).toString('base64').replaceAll('+', '-').replaceAll('/', '_'),
        ADMIN_EMAIL: admin.email,
        ADMIN_PASSWORD: admin.password,
        CHAT_MODEL: 'test-chat',
        OCR_MODEL: 'test-ocr',
        OLLAMA_BASE_URL: model,
        STATIC_DIR: '../frontend/dist',
        GUIDE_DIR: '../docs/.vitepress/dist',
      },
    },
  ],
})
