import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  outputDir: './node_modules/.playwright-results',
  use: {
    channel: process.env.PLAYWRIGHT_CHANNEL,
    viewport: { width: 375, height: 812 },
  },
})
